"""Local, incremental JSONL reader. No transcript bodies are retained."""
import json, os, sqlite3, time, re
from pathlib import Path
from collections import Counter
from contextlib import closing
from datetime import datetime, date, timedelta

HOME = Path(os.environ.get("CODEX_HOME", Path.home()/".codex"))


def streak_days(counts, today=None):
    """Count consecutive active days ending today (or yesterday if today is still quiet)."""
    day = today or date.today()
    if counts.get(day, 0) <= 0:
        day -= timedelta(days=1)
    streak = 0
    while counts.get(day, 0) > 0:
        streak += 1
        day -= timedelta(days=1)
    return streak

def desktop_thread(home=HOME):
    """None means unavailable, an empty string means a non-local page."""
    try:
        uri=(home/".codex-global-state.sqlite").as_uri()+"?mode=ro"
        with closing(sqlite3.connect(uri,uri=True,timeout=.04)) as con:
            row=con.execute("SELECT value FROM settings WHERE key='desktop-last-route-v1'").fetchone()
        if not row:return None
        route=json.loads(row[0])["route"]
        match=re.fullmatch(r"/local/([0-9a-fA-F-]{36})/?(?:[?#].*)?",route)
        return match[1].lower() if match else ""
    except (sqlite3.Error,OSError,ValueError,TypeError,KeyError):
        return None

def thread_key(route,title,titles):
    """The desktop route is shared. Prefer a unique title in the attached window."""
    if title and titles.get(route)!=title:
        matches=[key for key,name in titles.items() if name==title]
        if len(matches)==1:return matches[0]
        if matches:return None
    return route or None

def thread_titles(home=HOME):
    titles={}
    try:
        db=max(home.glob("state_*.sqlite"),key=lambda p:p.stat().st_mtime)
        with closing(sqlite3.connect(db.as_uri()+"?mode=ro",uri=True,timeout=.2)) as con:
            titles.update((i,title or "") for i,title in con.execute("select id,title from threads"))
    except (sqlite3.Error,ValueError,OSError):pass
    # The app's displayed name can differ from the first message in state_*.sqlite.
    try:
        with (home/"session_index.jsonl").open("rb") as stream:
            for line in stream:
                try:
                    row=json.loads(line)
                    name=row.get("thread_name")
                    if isinstance(name,str) and name:titles[row["id"]]=name
                except (ValueError,KeyError,TypeError,AttributeError):continue
    except OSError:pass
    return titles

def windows(limits):
    out = {}
    for key in ("primary","secondary"):
        w = limits.get(key) or {}
        mins = w.get("window_minutes")
        if mins in (300,10080) and isinstance(w.get("used_percent"),(int,float)):
            out[mins] = (100-w["used_percent"], w.get("resets_at") or 0)
    return out

class Session:
    def __init__(self):
        self.offset = self.stamp = self.last = self.start = self.rate_time = 0
        self.model = "Codex"
        self.status = "待机"
        self.info, self.rate, self.base_rate = {}, {}, {}
        self.total = self.base = self.turn = self.seconds = self.output = 0
        self.day, self.tools, self.parts, self.files = (Counter() for _ in range(4))
        self.history = []
        self.complete = self.compact = 0
        self.turns = self.turn_tools = 0
        self.last_tool = self.pending_tool = self.last_file = ""
        self.last_tool_time = 0

    def feed(self,row):
        dt = datetime.fromisoformat(row["timestamp"].replace("Z","+00:00")).astimezone()
        t = dt.timestamp()
        p = row.get("payload") or {}
        if not isinstance(p,dict): return
        kind, k = row.get("type"), p.get("type")
        self.last = t
        if kind=="turn_context":
            self.model = p.get("model") or self.model
        if kind=="compacted" or k=="context_compacted":
            self.compact += 1
            self.parts.clear()
        if kind=="response_item" or (kind=="event_msg" and k=="item_completed"):
            item = p if kind=="response_item" else p.get("item") or {}
            typ = item.get("type","")
            if kind=="response_item":
                cat = item.get("role") or typ
                self.parts[cat] += len(str(item.get("content") or item.get("output") or item.get("arguments") or ""))
            if typ in ("function_call","custom_tool_call","mcp_tool_call","command_execution","web_search"):
                name = item.get("name") or item.get("tool") or typ
                self.tools[name] += 1
                self.turn_tools += 1
                self.last_tool = name
                self.last_tool_time = t
                if name.endswith("request_user_input"):
                    self.status="等待确认"
                    self.pending_tool = name
                args = str(item.get("arguments") or item.get("command") or "")
                found_files = re.findall(r'[\w.-]+\.(?:py|js|ts|tsx|md|json|rs|go|cpp|html|css|ps1|txt|sql)\b',args,re.I)
                for f in set(found_files):
                    self.files[f]+=1
                if found_files:
                    self.last_file = found_files[-1]
                if "SKILL.md" in args: self.tools["Skill 文档引用"]+=1
            if typ=="function_call_output" and self.status=="等待确认":
                self.status="思考中"
                self.pending_tool=""
        if kind!="event_msg": return
        if k=="task_started":
            self.start,self.base,self.base_rate = t,self.total,self.rate
            self.output = self.info.get("total_token_usage",{}).get("output_tokens",0)
            self.turns += 1
            self.turn_tools = 0
            self.pending_tool = ""
            self.status="思考中"
        if k in ("exec_approval_request","apply_patch_approval_request","request_user_input","request_permissions"):
            self.status="等待确认"
            self.pending_tool = {
                "exec_approval_request": "执行命令",
                "apply_patch_approval_request": "修改文件",
                "request_user_input": "等待回复",
                "request_permissions": "权限请求",
            }.get(k, k)
        if k in ("task_complete","turn_aborted","task_aborted"):
            self.complete=t
            self.pending_tool=""
            self.status="已完成" if k=="task_complete" else "已中止"
            self.seconds=max(0,t-self.start) if self.start else 0
        if k!="token_count": return
        if self.status=="等待确认":
            self.status="思考中"
            self.pending_tool=""
        lim=p.get("rate_limits") or {}
        if lim.get("limit_id") in (None,"codex") and windows(lim):
            self.rate,self.rate_time=windows(lim),t
        info=p.get("info")
        if not info: return
        total=info["total_token_usage"]["total_tokens"]
        self.day[dt.date()]+=max(0,total-self.total)
        self.total,self.info=total,info
        self.turn=max(0,total-self.base)
        self.history.append((dt.strftime("%m-%d  %H:%M:%S"),self.ctx,total))
        self.history=self.history[-250:]

    @property
    def ctx(self): return (self.info.get("last_token_usage") or {}).get("total_tokens",0)
    @property
    def capacity(self): return self.info.get("model_context_window") or 0
    @property
    def ctx_ratio(self): return self.ctx/self.capacity if self.capacity else None
    @property
    def cache_hit(self):
        usage = self.info.get("total_token_usage") or {}
        inputs = usage.get("input_tokens", 0)
        return usage.get("cached_input_tokens", 0) / inputs if inputs else None
    @property
    def cached_tokens(self):
        return (self.info.get("total_token_usage") or {}).get("cached_input_tokens", 0)

    def elapsed(self, now=None):
        if self.status in ("思考中", "等待确认") and self.start:
            return max(0.0, (now if now is not None else time.time()) - self.start)
        return float(self.seconds)

    def update(self,path):
        stat=path.stat()
        stamp=(stat.st_mtime_ns,stat.st_size)
        if stat.st_size<self.offset: self.__init__()
        self.path=path
        if self.stamp==stamp: return
        with path.open("rb") as f:
            f.seek(self.offset)
            for line in f:
                if not line.endswith(b"\n"): break
                self.offset+=len(line)
                try: self.feed(json.loads(line))
                except (ValueError,KeyError,TypeError,AttributeError,OverflowError): continue
        self.stamp=stamp

class Store:
    def __init__(self):
        self.data,self.titles={},{}
        self.scan=0
    def read(self,refresh=False):
        if refresh or time.time()-self.scan>12:
            paths={}
            for folder in ("sessions","archived_sessions"):
                for path in (HOME/folder).rglob("rollout-*.jsonl"):
                    paths[path.stem[-36:]]=path
            self.paths=paths
            self.scan=time.time()
            self.titles=thread_titles()
        for i,path in self.paths.items():
            try: self.data.setdefault(i,Session()).update(path)
            except OSError: continue
        return self.data

