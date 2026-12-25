"""Render the README examples offline using built-in artwork and synthetic data."""
from datetime import date, timedelta
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import time

import observer as ui
from PySide6.QtCore import QRect
from PySide6.QtGui import QColor, QPainter
from child_hud import draw_strip, draw_usage, usage_rows, bubble_rect, draw_sparkle


OUT = Path(__file__).resolve().parent
MESSAGES = (
    ("你", "06-12  14:26", "帮我检查导出的表格，为什么最后一行没有合计？"),
    ("进度", "06-12  14:27", "我会用三行示例数据检查导出结果，再核对合计公式的范围。"),
    ("Codex", "06-12  14:28", "导出范围少算了最后一行。我已修正范围，并补了空表和单行数据的测试。"),
    ("你", "06-12  14:29", "还可以接着处理图表吗？"),
    ("Codex", "06-12  14:29", "可以。保留当前会话就能继续使用刚才的表格和测试结果。"),
    ("你", "06-12  14:30", "把这周的销售额按天画成折线图，标出最高点。"),
    ("Codex", "06-12  14:31", "折线图已放在汇总表右侧，周五的最高销售额已标出。"),
)


def demo():
    session = ui.Session()
    session.model, session.status = "Codex Demo", "已完成"
    session.turns, session.turn_tools, session.last_tool = 4, 3, "apply_patch"
    session.info = dict(
        model_context_window=258400, last_token_usage=dict(total_tokens=82430),
        total_token_usage=dict(input_tokens=156000, cached_input_tokens=139620,
                               output_tokens=6380, reasoning_output_tokens=1260))
    session.total, session.turn, session.seconds = 162380, 18320, 80
    session.output = 4812
    session.parts.update({"user": 1820, "assistant": 6450, "function_call": 2340, "function_call_output": 9180})
    session.tools.update({"apply_patch": 5, "exec_command": 8, "read_file": 6})
    session.files.update({"export.py": 4, "chart.py": 3, "test_export.py": 2})
    session.history = [
        ("06-12  14:26:10", 41200, 62400),
        ("06-12  14:28:05", 61800, 114200),
        ("06-12  14:31:12", 82430, 162380),
    ]
    today = date.today()
    for i, val in enumerate((162380, 94200, 128400, 76100, 112000)):
        session.day[today - timedelta(days=i)] = val
    now = time.time()
    session.rate = {300: (72, now + 9120), 10080: (29, now + 273600)}
    return session


def hud(panel, s):
    """Use the native drawing functions on an isolated background."""
    a, b = s.rate[300], s.rate[10080]
    items = (
        ("上下文", ui.context(s), s.ctx / s.capacity, False),
        ("Token", ui.compact(s.total), None, False),
        ("5h", ui.left(a), None, False),
        ("每周", ui.left(b), None, False),
    )
    surface = ui.QPixmap(864, 940)
    surface.fill(QColor("#1a1a1f"))
    p = QPainter(surface)
    try:
        p.scale(2, 2)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        pet = (216, 244, 170, 170)
        p.drawPixmap(QRect(*pet), panel.frames[0])
        draw_sparkle(p, 376, 266, 7.5, "#c5a3ff")
        draw_sparkle(p, 392, 286, 5.0, "#7ee6c4")
        x, y, _, _, scale = bubble_rect(386, 470, pet, 1)
        p.save()
        p.translate(x, y)
        draw_usage(p, scale, usage_rows(s, a, b), ui.compact(s.total), True, panel.usage_meta())
        p.restore()
        p.translate(22, 430)
        draw_strip(p, 388, 24, 1, items, (26, 26, 31), False)
    finally:
        p.end()
    if not surface.save(str(OUT / "hud.png")):
        raise OSError("Cannot save HUD preview")


def main():
    os.environ["QT_SCALE_FACTOR"] = "1.5"
    app = ui.app = ui.QApplication([])
    app.setStyleSheet(ui.CSS)
    ui.Reader.run = lambda _: None
    ui.Panel.custom_skins = False
    ui.QSystemTrayIcon.show = lambda _: None
    with TemporaryDirectory() as folder:
        panel = ui.Panel(Path(folder) / "preview.json")
        panel.setAttribute(ui.Qt.WA_DontShowOnScreen)
        session = demo()
        panel.receive(({"sample": session}, {"sample": "示例会话"}, "sample"))
        panel.show()
        app.processEvents()
        panel.over.summarize(MESSAGES)
        panel.chat.messages = MESSAGES
        panel.chat.display(True)
        panel.note.setText("演示数据   ·   示例会话")
        for tab, name in ((panel.tabs.widget(0), "preview.png"), (panel.chat, "chat.png")):
            panel.tabs.setCurrentWidget(tab)
            for _ in range(4):
                app.processEvents()
            if not panel.grab().save(str(OUT / name)):
                raise OSError("Cannot save " + name)
        hud(panel, session)
        panel.reader.wait()
        panel.hide()


if __name__ == "__main__":
    main()
