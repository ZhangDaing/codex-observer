"""Render the README examples offline using built-in artwork and synthetic data."""
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import time

import observer as ui
from child_hud import draw_strip, draw_usage, usage_rows, bubble_rect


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
    session.info = dict(
        model_context_window=258400, last_token_usage=dict(total_tokens=82430),
        total_token_usage=dict(input_tokens=156000, cached_input_tokens=139620,
                               output_tokens=6380, reasoning_output_tokens=1260))
    session.total, session.turn, session.seconds = 162380, 18320, 80
    session.output = 4812
    now = time.time()
    session.rate = {300: (72, now+9120), 10080: (29, now+273600)}
    return session


def hud(panel, s):
    """Use the native drawing functions on an isolated background."""
    a, b = s.rate[300], s.rate[10080]
    items = (("上下文", ui.context(s), s.ctx/s.capacity), ("Token", ui.compact(s.total), None),
             ("5h", ui.left(a), None), ("每周", ui.left(b), None))
    surface = ui.QPixmap(864, 788)
    surface.fill(ui.QColor("#1a1a1a"))
    p = ui.QPainter(surface)
    try:
        p.scale(2, 2)
        p.setRenderHint(ui.QPainter.Antialiasing)
        p.setRenderHint(ui.QPainter.SmoothPixmapTransform)
        pet = (276, 234, 110, 110)
        p.drawPixmap(ui.QRect(*pet), panel.pet.frames[0][0])
        x, y, _, _, scale = bubble_rect(386, 394, pet, 1)
        p.save()
        p.translate(x, y)
        draw_usage(p, scale, usage_rows(s, a, b), ui.compact(s.total), True)
        p.restore()
        p.translate(22, 354)
        draw_strip(p, 388, 24, 1, items, (26, 26, 26), False)
    finally:
        p.end()
    if not surface.save(str(OUT/"hud.png")):
        raise OSError("Cannot save HUD preview")


def dashboard(session, folder):
    """Load the actual plugin HTML with a demo result, without invoking the MCP server."""
    edge = Path(os.environ.get("ProgramFiles(x86)", "C:/Program Files (x86)")) / "Microsoft/Edge/Application/msedge.exe"
    page = (OUT/"plugins/codex-observer/panel.html").read_text(encoding="utf8")
    usage = session.info["total_token_usage"]
    stamp = "06-12 14:31"
    data = dict(model=session.model, status=session.status, at=stamp, quotaAt=stamp,
                sid="demo", total=session.total, turn=session.turn, used=session.ctx,
                cap=session.capacity, inp=usage["input_tokens"], out=usage["output_tokens"],
                cached=usage["cached_input_tokens"], reasoning=usage["reasoning_output_tokens"],
                speed=round((usage["output_tokens"]-session.output)/session.seconds, 1))
    for key, minutes, cost in (("short", 300, 3), ("week", 10080, 1)):
        left, reset = session.rate[minutes]
        data[key] = dict(left=left, reset=reset, cost=cost)
    fixture = json.dumps(dict(structuredContent=data))
    html = folder/"demo.html"
    html.write_text(page.replace("</script>", "\napply("+fixture+");</script>"), encoding="utf8")
    shot = folder/"dashboard.png"
    subprocess.run([str(edge), "--headless", "--disable-gpu", "--no-first-run",
                    "--disable-background-networking", "--hide-scrollbars",
                    "--user-data-dir="+str(folder/"browser"), "--window-size=780,960",
                    "--force-device-scale-factor=1", "--screenshot="+str(shot), html.as_uri()],
                   creationflags=subprocess.CREATE_NO_WINDOW, check=True, timeout=45)
    (OUT/"dashboard.png").write_bytes(shot.read_bytes())


def main():
    os.environ["QT_SCALE_FACTOR"] = "1.5"
    app = ui.app = ui.QApplication([])
    app.setStyleSheet(ui.CSS)
    ui.Reader.run = lambda _: None
    ui.Panel.position = lambda _: None
    ui.Panel.auto_dock = True
    ui.QSystemTrayIcon.show = lambda _: None
    with TemporaryDirectory() as folder:
        panel = ui.Panel(Path(folder) / "preview.json")
        panel.setAttribute(ui.Qt.WA_DontShowOnScreen)
        logo = panel.pet.frames[0][0].scaled(72, 72, ui.Qt.KeepAspectRatio, ui.Qt.SmoothTransformation)
        logo.setDevicePixelRatio(1.5)
        panel.title_area.findChild(ui.QLabel).setPixmap(logo)
        for button in panel.findChildren(ui.QPushButton):
            if button.text() == "退出":
                button.setText("退出挂件")
        session = demo()
        panel.receive(({"sample": session}, {"sample": "示例会话"}))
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
            if not panel.grab().save(str(OUT/name)):
                raise OSError("Cannot save "+name)
        hud(panel, session)
        panel.reader.wait()
        panel.hide()
        if "--dashboard" in sys.argv:
            dashboard(session, Path(folder))


if __name__ == "__main__":
    main()
