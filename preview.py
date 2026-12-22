"""Reproduce the README screenshot entirely from fictional data."""
import observer as o
from pathlib import Path
from test_usage import count,event
from datetime import date,timedelta
o.app=o.QApplication([])
o.app.setStyleSheet(o.CSS)
o.Panel.position=lambda s:None
o.Reader.run=lambda s:None
p=o.Panel(Path("unused-preview.json"))
s=o.Session()
s.feed(count(114000))
s.feed(event("task_started"))
s.feed(count(142865))
s.feed(event("task_complete"))
s.model="Codex Demo"
s.seconds=64
s.info.update(model_context_window=258400,last_token_usage=dict(total_tokens=68417))
s.info["total_token_usage"].update(input_tokens=138000,cached_input_tokens=116900,output_tokens=4865,reasoning_output_tokens=1234)
s.rate={300:(81,0),10080:(62,0)}
s.base_rate={300:(84,0),10080:(63,0)}
p.receive(({"sample":s},{}))
p.note.setText("演示数据   ·   示例会话")
p.grab().save("preview.png")
p.cfg["sound"]=False
p.cycle()
assert p.stage==1
p.cycle()
assert p.stage==2
p.cycle()
assert not p.until
p.checked(True)
assert p.waiting()
p.checked(False)
assert not p.waiting()
p.reader.wait()

