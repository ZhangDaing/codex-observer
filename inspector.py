from html import escape

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QWidget, QLabel, QPushButton, QVBoxLayout, QHBoxLayout, QGridLayout,
    QTextBrowser, QLineEdit, QProgressBar, QSizePolicy, QFrame, QComboBox,
)
from PySide6.QtGui import QPainter, QPen, QColor
from child_hud import usage_rows


CSS = """
QWidget {font:13px 'Microsoft YaHei UI';color:#ededed;background:#202020;selection-background-color:#465b78}
QWidget#panel {border:1px solid #474747}
QLabel, QCheckBox {background:transparent}
QLabel#title {font-size:17px;font-weight:600}
QLabel#strong {font-size:14px;font-weight:600}
QLabel#muted {font-size:12px;color:#b1b1b1}
QLabel#status {font-size:12px;color:#8adfc0}
QPushButton, QToolButton, QComboBox, QSpinBox, QLineEdit {
    background:#2b2b2b;border:1px solid #424242;border-radius:8px;padding:7px 10px}
QPushButton:hover,QToolButton:hover,QComboBox:hover {background:#393939}
QPushButton:pressed {background:#494949}
QPushButton#link {background:transparent;color:#c0c0c0;border:0;padding:4px}
QPushButton#link:hover {color:white;background:#383838}
QComboBox::drop-down {border:0;width:26px}
QComboBox QAbstractItemView,QMenu {background:#292929;border:1px solid #464646;padding:5px;selection-background-color:#424242}
QMenu::item {padding:6px 14px}
QMenu::item:selected {background:#404040}
QTextBrowser,QFrame#card {background:#282828;border:1px solid #393939;border-radius:12px}
QTabWidget::pane {border:0}
QTabBar::tab {background:#202020;padding:9px 14px;color:#aaa;border-bottom:2px solid #202020}
QTabBar::tab:hover {color:#eee}
QTabBar::tab:selected {color:#fafafa;border-bottom:2px solid #eee}
QCheckBox {padding:5px}
QToolTip {background:#303030;color:white;border:1px solid #484848}
QScrollBar:vertical {background:transparent;width:9px;margin:5px 1px}
QScrollBar::handle:vertical {background:#5b5b5b;border-radius:3px;min-height:28px}
QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {height:0}
QScrollBar::add-page:vertical,QScrollBar::sub-page:vertical {background:none}
"""


def label(text="", style=""):
    widget = QLabel()
    widget.setTextFormat(Qt.PlainText)
    widget.setObjectName(style)
    widget.setText(text)
    return widget


class Selector(QComboBox):
    def paintEvent(self, event):
        super().paintEvent(event)
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(QColor("#ccc"), 1.4))
        x, y = self.width()-16, self.height()//2
        p.drawLine(x-4, y-2, x, y+2)
        p.drawLine(x, y+2, x+4, y-2)
        p.end()


def card(parent):
    frame = QFrame()
    frame.setObjectName("card")
    parent.addWidget(frame)
    layout = QVBoxLayout(frame)
    layout.setContentsMargins(16, 15, 16, 15)
    layout.setSpacing(10)
    return layout


class Overview(QWidget):
    def __init__(self, open_chat):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 12, 0, 0)
        layout.setSpacing(10)
        meters = card(layout)
        header = QHBoxLayout()
        self.model = label("", "strong")
        self.state = label("", "status")
        header.addWidget(self.model)
        header.addStretch()
        header.addWidget(self.state)
        meters.addLayout(header)
        self.rows = []
        for _ in range(3):
            name, value, detail = label(), label("", "strong"), label("", "muted")
            line = QHBoxLayout()
            name.setFixedWidth(82)
            line.addWidget(name)
            line.addWidget(value)
            line.addStretch()
            line.addWidget(detail)
            meters.addLayout(line)
            bar = QProgressBar()
            bar.setTextVisible(False)
            bar.setFixedHeight(6)
            bar.setRange(0, 1000)
            meters.addWidget(bar)
            self.rows.append((name, value, detail, bar))

        stats = card(layout)
        self.total = label("", "strong")
        stats.addWidget(self.total)
        grid = QGridLayout()
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(7)
        self.values = []
        for i, name in enumerate(("输入", "输出", "缓存命中", "推理", "本轮新增", "平均输出")):
            x, y = i % 3, (i // 3) * 2
            grid.addWidget(label(name, "muted"), y, x)
            value = label()
            grid.addWidget(value, y + 1, x)
            self.values.append(value)
            grid.setColumnStretch(x, 1)
        self.values[-1].setToolTip("本轮平均输出速度，含等待时间")
        stats.addLayout(grid)

        recent = card(layout)
        row = QHBoxLayout()
        row.addWidget(label("最近对话", "strong"))
        row.addStretch()
        link = QPushButton("全部对话  ›")
        link.setObjectName("link")
        link.clicked.connect(open_chat)
        row.addWidget(link)
        recent.addLayout(row)
        self.preview = []
        for title in ("你", "Codex"):
            row = QHBoxLayout()
            name = label(title, "muted")
            name.setFixedWidth(54)
            row.addWidget(name, 0, Qt.AlignTop)
            text = label()
            text.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
            text.setAlignment(Qt.AlignTop | Qt.AlignLeft)
            text.setFixedHeight(text.fontMetrics().lineSpacing() * (2 if title=="你" else 3) + 3)
            text.setTextInteractionFlags(Qt.TextSelectableByMouse)
            self.preview.append(text)
            row.addWidget(text, 1)
            recent.addLayout(row)
        self.summary = ["—", "—"]
        layout.addStretch()

    def summarize(self, messages):
        user = next((i for i in range(len(messages)-1, -1, -1) if messages[i][0]=="你"), -1)
        answer = next((m[2] for m in reversed(messages[user+1:]) if m[0] != "你"), "—")
        self.summary = [messages[user][2] if user >= 0 else "—", answer]
        self.fit()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.fit()

    def fit(self):
        for item, text, limit in zip(self.preview, self.summary, (2, 3)):
            metrics = item.fontMetrics()
            room = max(40, item.width()-3)
            rest = " ".join(text[:1000].split())
            lines = []
            for _ in range(limit-1):
                if metrics.horizontalAdvance(rest) <= room:
                    break
                lo, hi = 1, len(rest)
                while hi-lo > 1:
                    mid = (lo+hi)//2
                    if metrics.horizontalAdvance(rest[:mid]) <= room:
                        lo = mid
                    else:
                        hi = mid
                lines.append(rest[:lo])
                rest = rest[lo:].lstrip()
            lines.append(metrics.elidedText(rest, Qt.ElideRight, room))
            item.setText("\n".join(lines))

    def refresh(self, s, a, b, state, compact, turn):
        self.model.setText(s.model)
        self.state.setText(state)
        for i, (data, widgets) in enumerate(zip(usage_rows(s, a, b), self.rows)):
            name, value, detail, bar = widgets
            title, percent, info, fraction = data
            name.setText(title)
            value.setText(percent)
            detail.setText(info)
            color = "#83b6fa" if i == 2 else "#ecae59" if fraction is not None and fraction < .35 else "#55cba5"
            bar.setStyleSheet("QProgressBar{background:#444;border:0;border-radius:3px}"
                              "QProgressBar::chunk{border-radius:3px;background:"+color+"}")
            bar.setValue(round(1000 * min(1, max(0, fraction or 0))))
        self.total.setText(f"会话累计   {compact(s.total)} Token")
        usage = s.info.get("total_token_usage") or {}
        inputs, outputs = usage.get("input_tokens", 0), usage.get("output_tokens", 0)
        hit = usage.get("cached_input_tokens", 0) / inputs if inputs else None
        speed = max(0, outputs - s.output) / s.seconds if s.seconds else None
        values = (compact(inputs), compact(outputs), f"{hit:.1%}" if hit is not None else "—",
                  compact(usage.get("reasoning_output_tokens", 0)), "+"+compact(s.turn),
                  f"{speed:.1f} tok/s" if speed is not None else "—")
        for widget, value in zip(self.values, values):
            widget.setText(value)
        self.values[-2].setToolTip(turn(s))


class Conversation(QWidget):
    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 12, 0, 0)
        row = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText("搜索当前会话")
        self.search.setClearButtonEnabled(True)
        self.count = label("", "muted")
        row.addWidget(self.search)
        row.addWidget(self.count)
        layout.addLayout(row)
        self.body = QTextBrowser()
        self.body.setOpenLinks(False)
        self.body.document().setDocumentMargin(16)
        layout.addWidget(self.body)
        self.messages = ()
        self.follow = True
        self.to_end = QTimer(self)
        self.to_end.setSingleShot(True)
        self.to_end.timeout.connect(self.scroll_latest)
        scroll = self.body.verticalScrollBar()
        scroll.rangeChanged.connect(self.range_changed)
        scroll.valueChanged.connect(self.scrolled)
        self.search.textChanged.connect(lambda: self.display(True))

    def range_changed(self, low, high):
        if self.follow and self.isVisible():
            self.to_end.start(0)

    def scrolled(self, value):
        self.follow = value >= self.body.verticalScrollBar().maximum()-10
        if not self.follow:
            self.to_end.stop()

    def scroll_latest(self):
        # Qt lays out long rich text lazily once the tab has its final width.
        self.body.document().documentLayout().documentSize()
        scroll = self.body.verticalScrollBar()
        scroll.setValue(scroll.maximum())

    def showEvent(self, event):
        super().showEvent(event)
        if self.follow:
            self.to_end.start(0)

    def hideEvent(self, event):
        scroll = self.body.verticalScrollBar()
        self.follow = scroll.value() >= scroll.maximum()-10
        super().hideEvent(event)

    def display(self, reset=False):
        query = self.search.text().strip().casefold()
        scroll = self.body.verticalScrollBar()
        old = scroll.value()
        end = reset or old >= scroll.maximum()-10
        blocks = []
        for who, at, text in self.messages:
            if query and query not in text.casefold():
                continue
            color = {"你":"#9cc4fc", "Codex":"#86dfbd", "进度":"#b8b8b8"}[who]
            content = escape(text).replace("\n", "<br>")
            blocks.append(f'<p style="margin-top:16px;margin-bottom:5px"><b style="color:{color}">{who}</b>'
                          f'　<span style="color:#aaa;font-size:12px">{at}</span></p>'
                          f'<p style="margin-top:0;line-height:145%;white-space:pre-wrap">{content}</p>')
        self.count.setText(f"{len(blocks)} 条")
        self.body.setHtml("".join(blocks) or ("没有匹配的消息" if query else "暂无可显示的对话"))
        scroll.setValue(scroll.maximum() if end else old)
        self.follow = end
        if end and self.isVisible():
            self.to_end.start(0)
