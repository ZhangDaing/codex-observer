import json
import sys
import tempfile
import unittest
from pathlib import Path

from chat import Transcript, visible_message

if sys.platform == "win32":
    from child_hud import StableSlot


def event(kind, **data):
    return dict(type="event_msg", timestamp="2026-01-01T00:00:00Z",
                payload=dict(type=kind, **data))


def completed(role, body, phase=None):
    return event("item_completed", item=dict(type=role, phase=phase,
                 content=[dict(type="Text", text=body)]))


class MessageTests(unittest.TestCase):
    def test_visible_only(self):
        self.assertIsNone(visible_message(completed("Reasoning", "secret")))
        self.assertIsNone(visible_message(completed("CommandExecution", "secret")))
        self.assertIsNone(visible_message(dict(type="response_item", payload={"role": "developer"})))
        self.assertEqual(visible_message(completed("AgentMessage", "abc", "commentary"))[0], "进度")
        self.assertEqual(visible_message(completed("AgentMessage", "abc", "final_answer"))[0], "Codex")
        row = completed("UserMessage", "# Files mentioned by the user:\nfile\n# My request:\nhello")
        row["payload"]["item"]["content"].append(dict(type="localImage", path="secret"))
        self.assertEqual(visible_message(row)[2], "hello\n[图片]")

    def test_incremental_and_switch(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/"session"
            path.write_bytes(b"invalid\n"+json.dumps(completed("UserMessage", "abc")).encode())
            t = Transcript()
            self.assertEqual(t.read(path), ())
            with path.open("a") as f:
                f.write("\n"+json.dumps(event("user_message", message="abc"))+"\n")
                f.write(json.dumps(event("agent_message", message="ok"))+"\n")
            self.assertEqual([m[2] for m in t.read(path)], ["abc", "ok"])
            self.assertIsNone(t.read(path))
            other = Path(folder)/"other"
            other.touch()
            self.assertEqual(t.read(other), ())
            self.assertEqual(len(t.read(path)), 2)
            path.write_bytes(b"")
            self.assertEqual(t.read(path), ())


@unittest.skipUnless(sys.platform == "win32", "Windows toolbar")
class SlotTests(unittest.TestCase):
    def setUp(self):
        self.slot = StableSlot()
        self.slot.observe((480, 437, 38, 1549))

    def layout(self):
        return self.slot.layout(1549, 977, 1, 10)

    def test_position_and_misses(self):
        expected = (504, 927, 388, 24, 1, 4)
        self.assertEqual(self.layout(), expected)
        for measurement in (None, None, (482, 435, 39, 1549), (510, 270, 54, 1549), (480, 437, 38, 1549)):
            self.slot.observe(measurement)
            self.assertEqual(self.layout(), expected)
        for _ in range(3):
            self.slot.observe(None)
        self.assertIsNone(self.layout())

    def test_resize(self):
        self.assertIsNone(self.slot.layout(1100, 977, 1, 10))
        for gap, count in ((300, 3), (222, 2), (160, None)):
            for _ in range(2):
                self.slot.observe((450, gap, 38, 1549))
            layout = self.layout()
            if count:
                self.assertEqual(layout[-1], count)
                self.assertEqual(layout[1], 927)
                self.assertEqual(layout[3], 24)
                self.assertLessEqual(layout[2], gap-24)
            else:
                self.assertIsNone(layout)
