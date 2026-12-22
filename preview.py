"""Render a synthetic Windows panel preview without opening Codex or reading sessions."""
from pathlib import Path
from tempfile import TemporaryDirectory
import observer as ui


def main():
    app = ui.app = ui.QApplication([])
    app.setStyleSheet(ui.CSS)
    ui.Reader.run = lambda _: None
    ui.Panel.position = lambda _: None
    ui.Panel.auto_dock = True
    ui.QSystemTrayIcon.show = lambda _: None
    with TemporaryDirectory() as folder:
        panel = ui.Panel(Path(folder) / "preview.json")
        panel.setAttribute(ui.Qt.WA_DontShowOnScreen)
        for button in panel.findChildren(ui.QPushButton):
            if button.text() == "退出":
                button.setText("退出挂件")
        session = ui.Session()
        session.model, session.status = "Codex Demo", "已完成"
        session.info = dict(
            model_context_window=258400, last_token_usage=dict(total_tokens=68417),
            total_token_usage=dict(input_tokens=138000, cached_input_tokens=116900,
                                   output_tokens=4865, reasoning_output_tokens=1234))
        session.total, session.turn, session.seconds = 142865, 28865, 64
        now = ui.time.time()
        session.rate = {300: (81, now+4980), 10080: (32, now+352800)}
        panel.receive(({"sample": session}, {"sample": "示例会话"}))
        panel.show()
        app.processEvents()
        panel.over.summarize((("你", "", "上下文还剩多少？可以继续这个会话吗？"),
                              ("Codex", "", "上次请求用了约 26.5% 的上下文，还可以继续。想查看哪些内容占得多，可以点「上下文」。")))
        panel.note.setText("演示数据   ·   示例会话")
        for _ in range(3):
            app.processEvents()
        assert panel.grab().save(str(Path(__file__).with_name("preview.png")))
        panel.reader.wait()
        panel.hide()


if __name__ == "__main__":
    main()
