import unittest, json, tempfile
from pathlib import Path
from usage import Session,windows

def event(k,**extra):
    return dict(timestamp="2026-01-01T12:30:00Z",type="event_msg",payload=dict(type=k,**extra))

def count(n):
    return event("token_count",info=dict(total_token_usage=dict(total_tokens=n),last_token_usage=dict(total_tokens=40),model_context_window=200))

class Tests(unittest.TestCase):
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
