"""Read-only MCP Apps server. No network, credentials or conversation bodies in responses."""
import sys,json,time
from pathlib import Path
from collections import Counter
from datetime import date,datetime,timedelta
from usage import Store,Session

URI="ui://codex-observer/dashboard-v3.html"
MIME="text/html;profile=mcp-app"
ROOT=Path(__file__).parent
import base64,os
POSES = ("idle", "eat", "wait", "grin", "xd")


def read_skin(folder):
    images = {}
    for name in POSES:
        try:
            with (folder / (name+".webp")).open("rb") as f:
                raw = f.read(131073)
        except OSError:
            return {}
        if len(raw)>131072 or raw[:4]!=b"RIFF" or raw[8:12]!=b"WEBP":
            return {}
        images[name] = "data:image/webp;base64," + base64.b64encode(raw).decode("ascii")
    return images


def dashboard(custom=True):
    images = {}
    if custom and os.environ.get("LOCALAPPDATA"):
        images = read_skin(Path(os.environ["LOCALAPPDATA"])/"CodexObserver"/"skins"/"gpt-q")
    if not images:
        images = read_skin(ROOT/"assets"/"gpt-q")
    page = (ROOT/"panel.html").read_text("utf8")
    return page.replace(' src="assets/gpt-q/idle.webp"', '').replace("/*SKINS*/{}", json.dumps(images))


db=Store()
TOOL={"name":"show_observer","description":"Open local Codex usage, context and quota dashboard. Uses recent activity, not active tab.","inputSchema":{"type":"object","properties":{"session":{"type":"string","maxLength":12}},"additionalProperties":False},"annotations":{"readOnlyHint":True,"destructiveHint":False,"openWorldHint":False,"idempotentHint":True},"_meta":{"ui":{"resourceUri":URI,"visibility":["model","app"]},"openai/ui":{"entrypoints":[{"type":"global"}]}}}
RESOURCE={"uri":URI,"name":"观察窗","mimeType":MIME}

def stamp(t):return datetime.fromtimestamp(t).strftime("%m-%d %H:%M") if t else "—"

def snapshot(key=""):
    rows=sorted(((i[:12],s) for i,s in db.read().items() if s.model!="codex-auto-review" and s.info),key=lambda x:-x[1].last)
    s=next((s for i,s in rows if i==key),rows[0][1] if rows else Session())
    recent=max((s for _,s in rows),key=lambda s:s.rate_time,default=s)
    days=Counter()
    for _,row in rows:days.update(row.day)
    usage=s.info.get("total_token_usage") or {}
    def rate(k):
        w=recent.rate.get(k)
        if not w or (w[1] and w[1]<=time.time()):return None
        return {"left":w[0],"reset":w[1],"cost":round(s.base_rate[k][0]-s.rate[k][0],2) if k in s.base_rate and k in s.rate and s.base_rate[k][1]==s.rate[k][1] and s.base_rate[k][0]>=s.rate[k][0] else None}
    data=dict(sid=next((i for i,r in rows if r is s),""),complete=s.complete,model=s.model,status=s.status,at=stamp(s.last),quotaAt=stamp(recent.rate_time),short=rate(300),week=rate(10080),used=s.ctx,cap=s.capacity,total=s.total,turn=s.turn,inp=usage.get("input_tokens",0),out=usage.get("output_tokens",0),cached=usage.get("cached_input_tokens",0),reasoning=usage.get("reasoning_output_tokens",0),compact=s.compact,seconds=round(s.seconds),speed=round((usage.get("output_tokens",0)-s.output)/s.seconds,1) if s.seconds else None)
    private=dict(sessions=[[i,stamp(r.last)+" · "+r.model+" · "+i[:6]] for i,r in rows[:150]],days=[(str(date.today()-timedelta(days=i)),days[date.today()-timedelta(days=i)]) for i in reversed(range(126))],history=s.history,parts=s.parts.most_common(20),tools=s.tools.most_common(20),files=s.files.most_common(20))
    def pct(w):return str(w["left"])+"%" if w else "未知"
    ctx=f"{100*s.ctx/s.capacity:.1f}%" if s.capacity else "未知"
    summary=f"{'指定' if key and any(i==key for i,_ in rows) else '最近活动'}会话 {data['at']} · 上下文 {ctx} · 累计 {s.total:,} Token · 额度快照 {data['quotaAt']} · 5h 剩余 {pct(data['short'])} · 周剩余 {pct(data['week'])}"
    return {"content":[{"type":"text","text":summary}],"structuredContent":data,"_meta":{"local":private}}

def call(method,p):
    if method=="initialize":
        v=p.get("protocolVersion")
        return {"protocolVersion":v if v in ("2024-11-05","2025-03-26","2025-06-18","2025-11-25") else "2025-11-25","capabilities":{"tools":{},"resources":{}},"serverInfo":{"name":"codex-observer","version":"0.3.0"}}
    if method=="ping":return {}
    if method=="tools/list":return {"tools":[TOOL]}
    if method=="resources/list":return {"resources":[RESOURCE]}
    if method=="resources/templates/list":return {"resourceTemplates":[]}
    if method=="resources/read" and p.get("uri")==URI:
        return {"contents":[dict(RESOURCE,text=dashboard(),_meta={"ui":{"csp":{"connectDomains":[],"resourceDomains":[]}}})]}
    if method=="tools/call" and p.get("name")==TOOL["name"]:
        return snapshot((p.get("arguments") or {}).get("session",""))
    raise KeyError()

if __name__=="__main__":
    if '--export' in sys.argv:
        # Offline interactive fallback. No titles, file list, or tool parameters included.
        result=snapshot()
        info=result['_meta']['local']
        for name in ('sessions','files','tools'):info[name]=[]
        payload=json.dumps(result).replace('<','\\u003c')
        script="apply("+payload+");$('sessions').hidden=true;$('refresh').hidden=true;$('live').parentNode.hidden=true;$('msg').textContent='本地快照 · 再次打开观察窗可更新数据';"
        path=Path(sys.argv[sys.argv.index('--export')+1])
        with path.open('x',encoding='utf8') as out:
            out.write(dashboard().replace('</script>',script+'</script>'))
        sys.exit(0)
    if '--summary' in sys.argv:
        print(snapshot()['content'][0]['text'])
        sys.exit(0)
    for raw in sys.stdin.buffer:
        res={"jsonrpc":"2.0","id":None}
        try:
            msg=json.loads(raw)
            if "id" not in msg:continue
            res["id"]=msg["id"]
            res["result"]=call(msg["method"],msg.get("params") or {})
        except KeyError:res["error"]={"code":-32601,"message":"Unknown method or target"}
        except Exception:res["error"]={"code":-32603,"message":"Unable to read local statistics"}
        print(json.dumps(res),flush=True)
