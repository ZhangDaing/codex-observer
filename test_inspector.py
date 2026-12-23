import json
import sys
import tempfile
import unittest
from pathlib import Path

from chat import Transcript, visible_message

if sys.platform == "win32":
    from child_hud import StableSlot, bubble_rect, dock_after_drag, dock_position, facing
    from toolbar_tracker import measure, PERMISSION, MODEL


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


@unittest.skipUnless(sys.platform == "win32", "Windows pet")
class BubbleTests(unittest.TestCase):
    def test_bottom_dock(self):
        for dpi in (1, 1.5, 2):
            n = round(160*dpi)
            for x in (0, 120, 460, 780, 920):
                cfg = dock_after_drag(920+n, 720+n, (x, 720-round(35*dpi), n, n), dpi)
                self.assertEqual(cfg["side"], "bottom")
                self.assertEqual(facing(cfg), -1 if x<460 else 1)
                self.assertEqual(dock_position(920+n, 720+n, n, cfg), (x, 720))
                self.assertEqual(dock_position(1840+n, 800+n, n, cfg), (2*x, 800))

    def test_return_to_sides(self):
        for x, side, expected in ((180,"left",0),(740,"right",900)):
            cfg = dock_after_drag(1000, 800, (x,350,100,100), 1)
            self.assertEqual(cfg["side"], side)
            self.assertEqual(dock_position(1000,800,100,cfg), (expected,350))
            self.assertEqual(dock_position(1000,800,100,dict(side=side,y=1)), (expected,700))

    def test_shared_edge(self):
        for dpi in (1, 1.25, 1.5, 2):
            n = round(108*dpi)
            for x in (0, 400, 1500-n):
                for y in (12, 900-n):
                    pet = (x, y, n, n)
                    a, b, width, height, _ = bubble_rect(1500, 900, pet, dpi)
                    for caption in (50, 76, 145):
                        i, j, w, h, _ = bubble_rect(1500, 900, pet, dpi, caption)
                        self.assertEqual((i, w), (a, width))
                        if y == 12:
                            self.assertEqual(j, b)
                            self.assertGreater(j, y+n)
                        else:
                            self.assertEqual(j+h, b+height)
                            self.assertLess(j+h, y)

    def test_small_clients(self):
        for W, B in ((300, 220), (470, 350), (900, 420)):
            for x in (0, W-120):
                for y in (0, 85, B-120):
                    for height in (50, 204):
                        a, b, w, h, _ = bubble_rect(W, B, (x,y,120,120), 1.25, height)
                        self.assertTrue(0 <= a < a+w <= W)
                        self.assertTrue(0 <= b < b+h <= B)


@unittest.skipUnless(sys.platform == "win32", "Windows toolbar")
class SlotTests(unittest.TestCase):
    def test_unavailable_pixel(self):
        import child_hud as hud
        from unittest.mock import patch
        with patch.object(hud.w, "GetDC", return_value=30), \
             patch.object(hud.w, "GetPixel", side_effect=hud.w.error("Pixel unavailable")), \
             patch.object(hud.w, "ReleaseDC") as release:
            self.assertIsNone(hud.sample_color((0,0)))
            release.assert_called_once_with(0,30)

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
        self.assertEqual(self.slot.layout(1529, 977, 1, 10), (494, 927, 388, 24, 1, 4))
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

    def test_composer_controls(self):
        self.assertTrue(PERMISSION.match("更改权限"))
        self.assertTrue(MODEL.match("GPT-5"))
        for name in ("发送", "停止生成", "中文候选", "麦克风"):
            self.assertFalse(MODEL.match(name))
        bounds = (10,10,1559,987)
        left = (420,935,490,963)
        self.assertEqual(measure(bounds,left,(927,935,1040,963)), (480,437,38,1549))
        self.assertIsNone(measure(bounds,left,(927,805,1040,833)))
