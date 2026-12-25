import json
import sys
import tempfile
import unittest
from pathlib import Path

from chat import Transcript, visible_message

if sys.platform == "win32":
    from child_hud import (
        StableSlot, bubble_rect, dock_after_drag, dock_position, facing,
        pet_motion, format_duration, speech_bubble_metrics, speech_bubble_rect,
    )
    from toolbar_tracker import measure, PERMISSION, MODEL
    from inspector import highlight_text, format_context_html, format_daily_html, format_usage_summary
    import observer as ui
    import sound as sfx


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


@unittest.skipUnless(sys.platform == "win32", "Windows widget")
class EnhancedFeatureTests(unittest.TestCase):
    def test_pet_motion_and_duration(self):
        self.assertEqual(format_duration(9), "9s")
        self.assertEqual(format_duration(75), "1m15s")
        self.assertEqual(format_duration(3665), "1h01m")
        sx, sy, dy, ang = pet_motion(0, 10.0, 0.0, animated=False)
        self.assertEqual((sx, sy, dy, ang), (1.0, 1.0, 0.0, 0.0))
        for pose in (0, 1):
            sx_a, sy_a, dy_a, ang_a = pet_motion(pose, 10.2, 0.0, hover=True, animated=True, side="right")
            self.assertEqual(dy_a, 0.0)
            self.assertEqual(ang_a, 0.0)
            self.assertLessEqual(sy_a, 1.01)
        sx_tap, sy_tap, dy_tap, _ = pet_motion(0, 10.08, 10.0, animated=True, side="right")
        self.assertNotEqual(sx_tap, sy_tap)
        self.assertEqual(dy_tap, 0.0)
        _, _, dy_wait, _ = pet_motion(2, 10.3, 0.0, animated=True)
        self.assertLessEqual(dy_wait, 0.0)

    def test_highlight_and_reports(self):
        out = highlight_text("Hello <Codex> world", "codex")
        self.assertIn("&lt;<span", out)
        self.assertIn("Codex</span>&gt;", out)

        s = ui.Session()
        s.model, s.status, s.total, s.turns = "gpt-5", "已完成", 12000, 2
        s.info = dict(
            model_context_window=100000,
            last_token_usage=dict(total_tokens=85000),
            total_token_usage=dict(input_tokens=10000, cached_input_tokens=8500, output_tokens=2000),
        )
        s.parts["user"] = 500
        s.tools["exec_command"] = 3
        s.history.append(("06-12  10:00:00", 85000, 12000))
        ctx_html = format_context_html(s, ui.compact, ui.context)
        self.assertIn("偏高提醒", ctx_html)
        self.assertIn("用户输入", ctx_html)
        self.assertIn("exec_command", ctx_html)

        summary = format_usage_summary(s, (70, 0), (50, 0), 20000, "测试会话", ui.compact, ui.left, ui.context)
        self.assertIn("测试会话", summary)
        self.assertIn("85.0%", summary)

        from datetime import date
        today = date.today()
        s.day[today] = 12000
        daily_html = format_daily_html(today, {today: 12000}, {"id1": s}, {"id1": "重点任务"}, 7, ui.compact, 3)
        self.assertIn("重点任务", daily_html)
        self.assertIn("连续活跃 3 天", daily_html)

    def test_smart_line_modes(self):
        s = ui.Session()
        s.model = "gpt-5"
        line, mood = ui.smart_line(s, (80, 0), (60, 0), dict(say="hello {model}", smart_lines=True), combo=3)
        self.assertEqual(mood, "love")
        self.assertTrue(line)
        line2, mood2 = ui.smart_line(s, (80, 0), (60, 0), dict(say="hello {model}", smart_lines=False), combo=0)
        self.assertEqual((line2, mood2), ("hello gpt-5", "chat"))

    def test_two_click_quota_cycle(self):
        from unittest.mock import patch
        from PySide6.QtWidgets import QApplication
        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as folder, \
             patch.object(ui.Reader, "run", lambda _: None), \
             patch.object(ui.QSystemTrayIcon, "show", lambda _: None):
            panel = ui.Panel(Path(folder) / "cfg.json")
            panel.cfg["sound"] = False
            stages = []
            for combo in (1, 2, 3, 4, 5, 6):
                panel.cycle(combo)
                stages.append((panel.stage, panel.caption.startswith("5h  ")))
            self.assertEqual(stages, [(1, True), (2, False), (1, True), (2, False), (1, True), (2, False)])
            panel.dismiss_bubble()
            self.assertEqual((panel.stage, panel.until), (0, 0))
            panel.reader.wait()
        app.processEvents()

    def test_sound_and_speech_bubble(self):
        from PySide6.QtWidgets import QApplication
        app = QApplication.instance() or QApplication([])
        for pack, _ in sfx.PACKS:
            for kind in ("tap", "combo", "done", "alert"):
                wav = sfx.build_wav(kind, pack, 0.7)
                self.assertEqual(wav[:4], b"RIFF")
                self.assertEqual(wav[8:12], b"WAVE")
                self.assertGreater(len(wav), 2000)
        self.assertTrue(sfx.cached_wav_path("tap", "soft", 0.7).is_file())
        if sys.platform == "win32":
            self.assertTrue(sfx.play("tap", "soft", 0.7))

        short_txt, sw, sh, _ = speech_bubble_metrics("再摸要炸毛咯~")
        long_txt, lw, lh, _ = speech_bubble_metrics("完成啦！✦  本轮 +18.3K Token\n◉  31.9%  ·  162.4K T  |  5h  72%  周  29%")
        self.assertEqual(short_txt, "再摸要炸毛咯~")
        self.assertLess(sw, lw)
        self.assertLess(sh, lh)

        for W, B, pet in ((1200, 800, (1040, 640, 160, 160)), (1200, 800, (0, 10, 160, 160)), (480, 320, (320, 160, 140, 140))):
            bx, by, w_px, h_px, _, tail_dir, _ = speech_bubble_rect(W, B, pet, 1.0, sw, sh)
            self.assertIn(tail_dir, ("up", "down", "left", "right"))
            self.assertTrue(0 <= bx and bx + w_px <= W)
            self.assertTrue(0 <= by and by + h_px <= B)
        app.processEvents()
