import unittest, json, tempfile, sqlite3
from pathlib import Path
from usage import Session,windows,desktop_thread,thread_key,thread_titles

def event(k,**extra):
    return dict(timestamp="2026-01-01T12:30:00Z",type="event_msg",payload=dict(type=k,**extra))

def count(n):
    return event("token_count",info=dict(total_token_usage=dict(total_tokens=n),last_token_usage=dict(total_tokens=40),model_context_window=200))

class Tests(unittest.TestCase):
    def test_desktop_navigation(self):
        with tempfile.TemporaryDirectory() as d:
            home=Path(d)
            self.assertIsNone(desktop_thread(home))
            path=home/".codex-global-state.sqlite"
            self.assertFalse(path.exists())
            key="12345678-1234-1234-1234-123456789abc"
            db=sqlite3.connect(path)
            try:
                db.execute("create table settings(key text primary key,value text)")
                for route,expected in [("/local/"+key,key),("/local/"+key+"?x=1",key),("/", ""),("/cloud/example","")]:
                    db.execute("replace into settings values('desktop-last-route-v1',?)",(json.dumps(dict(route=route)),))
                    db.commit()
                    self.assertEqual(desktop_thread(home),expected)
            finally:db.close()
    def test_toolbar_disambiguation(self):
        titles={"a":"同名","b":"同名","c":"工作区"}
        self.assertEqual(thread_key("a","同名",titles),"a")
        self.assertEqual(thread_key("a","工作区",titles),"c")
        self.assertEqual(thread_key(None,"工作区",titles),"c")
        self.assertEqual(thread_key("a","",titles),"a")
        self.assertIsNone(thread_key("c","同名",titles))
        self.assertIsNone(thread_key("","",titles))
    def test_rename(self):
        with tempfile.TemporaryDirectory() as d:
            home=Path(d)
            rows=[json.dumps(dict(id="a",thread_name=t)) for t in ("old","new")]
            (home/"session_index.jsonl").write_text("\n".join(rows+["{"]),encoding="utf8")
            self.assertEqual(thread_titles(home),{"a":"new"})
    def test_round(self):
        s=Session()
        for r in (count(50),event("task_started"),count(90),count(90),event("task_complete")):s.feed(r)
        self.assertEqual((s.turn,s.ctx,s.capacity,sum(s.day.values()),s.status),(40,40,200,90,"已完成"))
    def test_approval(self):
        s=Session()
        s.feed(event("exec_approval_request"))
        self.assertEqual(s.status,"等待确认")
        s.feed(event("turn_aborted"))
        self.assertEqual(s.status,"已中止")
    def test_windows(self):
        self.assertEqual(windows(dict(secondary=dict(window_minutes=300,used_percent=15),primary=dict(window_minutes=30,used_percent=3))),{300:(85,0)})
    def test_partial(self):
        with tempfile.TemporaryDirectory() as d:
            f=Path(d)/"fake"
            f.write_bytes(b"invalid\n"+json.dumps(count(15)).encode())
            s=Session();s.update(f)
            self.assertEqual(s.total,0)
            with f.open("ab") as out:out.write(b"\n")
            s.update(f);s.update(f)
            self.assertEqual(sum(s.day.values()),15)

if __name__=="__main__":unittest.main()
