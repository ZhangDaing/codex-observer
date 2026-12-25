from datetime import date, timedelta
from html import escape
import re

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QApplication, QWidget, QLabel, QPushButton, QVBoxLayout, QHBoxLayout, QGridLayout,
    QTextBrowser, QLineEdit, QProgressBar, QSizePolicy, QFrame, QComboBox, QFileDialog,
)
from PySide6.QtGui import QPainter, QPen, QColor
from child_hud import usage_rows, format_duration


CSS = """
QWidget {font:13px 'Microsoft YaHei UI';color:#eeedf5;background:#191821;selection-background-color:#574884}
QWidget#panel {border:1px solid #403b54;border-radius:14px}
QLabel, QCheckBox {background:transparent}
QLabel#title {font-size:17px;font-weight:700;color:#f7f5ff}
QLabel#badge {font-size:11px;font-weight:600;color:#d6c4ff;background:#2f2847;border:1px solid #4e4175;border-radius:9px;padding:1px 8px}
QLabel#strong {font-size:14px;font-weight:600;color:#f3f1fa}
QLabel#sectionTitle {font-size:13px;font-weight:600;color:#dcd7f0}
QLabel#muted {font-size:12px;color:#9d99b3}
QLabel#status {font-size:12px;font-weight:600;color:#8adfc0;padding:3px 10px;border-radius:10px;background:#203832}
QLabel#kpi {font-size:16px;font-weight:700;color:#f5f4fb}
QLabel#metricValue {font-size:15px;font-weight:700;color:#f1effa}
QLabel#avatarFrame {background:#262336;border:1px solid #4c436b;border-radius:14px;padding:2px}
QPushButton, QToolButton, QComboBox, QSpinBox, QLineEdit {
    background:#242330;border:1px solid #3a374c;border-radius:9px;padding:7px 11px;color:#eceaf6}
QPushButton:hover,QToolButton:hover,QComboBox:hover {background:#302d40;border-color:#5b537a}
QPushButton:pressed {background:#3c3752}
QPushButton#ghost {background:#22202d;border:1px solid #363347;border-radius:9px;padding:6px 12px;color:#d4cfe6;font-size:12px}
QPushButton#ghost:hover {background:#2f2c40;color:#ffffff;border-color:#574f78}
QPushButton#danger {background:#2a2028;border:1px solid #4d3240;border-radius:9px;padding:6px 12px;color:#f2a6b0;font-size:12px}
QPushButton#danger:hover {background:#3c2732;color:#ffd0d6;border-color:#78455a}
QPushButton#link {background:transparent;color:#b8b2cf;border:0;padding:4px 8px;border-radius:7px;font-size:12px}
QPushButton#link:hover {color:#ffffff;background:#312d45}
QPushButton#pill {background:#22212d;border:1px solid #373448;border-radius:13px;padding:4px 11px;font-size:12px;color:#b2adc7}
QPushButton#pill:hover {background:#302d42;color:#ffffff;border-color:#544b75}
QPushButton#pill:checked {background:#44366b;border-color:#a284f0;color:#f7f2ff;font-weight:600}
QComboBox::drop-down {border:0;width:28px}
QComboBox QAbstractItemView,QMenu {background:#242230;border:1px solid #484261;border-radius:8px;padding:5px;selection-background-color:#3d3559}
QMenu::item {padding:6px 14px;border-radius:6px}
QMenu::item:selected {background:#3d3559}
QTextBrowser,QFrame#card {background:#22212d;border:1px solid #333044;border-radius:13px}
QFrame#kpiCard {background:#22212d;border:1px solid #333044;border-radius:11px}
QFrame#metricTile {background:#1c1b26;border:1px solid #2e2b3e;border-radius:10px}
QFrame#bubbleUser {background:#1f2536;border:1px solid #303b57;border-radius:10px}
QFrame#bubbleCodex {background:#1d2b2a;border:1px solid #2b4540;border-radius:10px}
QTabWidget::pane {border:0;margin-top:6px}
QTabBar {background:#21202c;border:1px solid #322f42;border-radius:11px;padding:3px}
QTabBar::tab {background:transparent;padding:7px 13px;margin:0 1px;color:#9d98b5;border:0;border-radius:8px;font-size:12px;font-weight:500}
QTabBar::tab:hover {color:#f0edf9;background:#2b293a}
QTabBar::tab:selected {color:#ffffff;background:#3a3259;font-weight:600}
QCheckBox {spacing:9px;padding:4px 2px;color:#e5e2f2}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus {border-color:#9476e6}
QToolTip {background:#282538;color:#f5f3ff;border:1px solid #524873;border-radius:7px;padding:5px 8px}
QScrollBar:vertical {background:transparent;width:8px;margin:6px 1px}
QScrollBar::handle:vertical {background:#4d4866;border-radius:4px;min-height:28px}
QScrollBar::handle:vertical:hover {background:#69608a}
QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {height:0}
QScrollBar::add-page:vertical,QScrollBar::sub-page:vertical {background:none}
"""

PART_LABELS = {
    "user": ("用户输入", "#83b6fa"),
    "assistant": ("Codex 回复", "#55cba5"),
    "developer": ("系统 / 指令", "#b896ff"),
    "system": ("系统提示", "#b896ff"),
    "function_call": ("工具调用", "#ecae59"),
    "custom_tool_call": ("自定义工具", "#ecae59"),
    "mcp_tool_call": ("MCP 调用", "#e091d8"),
    "function_call_output": ("工具输出", "#68b5a0"),
    "custom_tool_call_output": ("工具输出", "#68b5a0"),
    "reasoning": ("推理过程", "#9d92c9"),
}

WEEKDAYS = ("周一", "周二", "周三", "周四", "周五", "周六", "周日")


def label(text="", style=""):
    widget = QLabel()
    widget.setTextFormat(Qt.PlainText)
    widget.setObjectName(style)
    widget.setText(text)
    return widget


def highlight_text(text, query):
    """HTML-escape text and highlight case-insensitive occurrences of query."""
    if not query:
        return escape(text).replace("\n", "<br>")
    pattern = re.compile(re.escape(query), re.I)
    out = []
    pos = 0
    for match in pattern.finditer(text):
        out.append(escape(text[pos:match.start()]))
        out.append(
            '<span style="background:#6348a8;color:#ffffff;border-radius:3px">'
            + escape(match.group(0)) + "</span>"
        )
        pos = match.end()
    out.append(escape(text[pos:]))
    return "".join(out).replace("\n", "<br>")


def format_usage_summary(s, a, b, today_total, title, compact_fn, left_fn, context_fn):
    usage = s.info.get("total_token_usage") or {}
    hit = s.cache_hit
    lines = [
        f"Codex Observer 用量摘要 · {title or s.model}",
        f"- 模型 / 状态：{s.model}（{s.status}）",
        f"- 剩余额度：5h {left_fn(a)} ｜ 每周 {left_fn(b)}",
        f"- 上下文：{context_fn(s)}（{compact_fn(s.ctx)} / {compact_fn(s.capacity)}）",
        f"- 会话累计：{compact_fn(s.total)} Token（输入 {compact_fn(usage.get('input_tokens', 0))}，输出 {compact_fn(usage.get('output_tokens', 0))}，缓存命中 {f'{hit:.1%}' if hit is not None else '—'}）",
        f"- 今日总计：{compact_fn(today_total)} Token",
    ]
    return "\n".join(lines)


def meter_bar(fraction, color, slots=14):
    """Render a crisp segmented progress bar compatible with Qt QTextBrowser."""
    clamped = min(1.0, max(0.0, fraction or 0.0))
    filled = round(slots * clamped)
    if clamped > 0 and filled == 0:
        filled = 1
    empty = slots - filled
    return (
        f"<span style='color:{color};font-size:11px;letter-spacing:1px'>{'▰' * filled}</span>"
        f"<span style='color:#353247;font-size:11px;letter-spacing:1px'>{'▰' * empty}</span>"
    )


def format_context_html(s, compact_fn, context_fn):
    ratio = s.ctx_ratio
    if ratio is None:
        health_tag, health_color, health_bg, advice = "等待数据", "#a8a5b8", "#272535", "发送一次对话后即可分析上下文构成。"
    elif ratio >= 0.90:
        health_tag, health_color, health_bg, advice = "即将触顶", "#f07178", "#352229", "上下文已超过 90%，建议尽快压缩或新开会话以保持质量。"
    elif ratio >= 0.78:
        health_tag, health_color, health_bg, advice = "偏高提醒", "#ecae59", "#342b20", "上下文偏高，留意自动压缩或将新任务拆到新会话。"
    else:
        health_tag, health_color, health_bg, advice = "状态健康", "#55cba5", "#1f302c", "上下文余量充足，可继续在当前会话深入讨论。"

    parts_total = sum(s.parts.values())
    html = [
        f"<table width='100%' cellspacing='0' cellpadding='10' style='background:{health_bg};border-radius:10px;margin-bottom:14px'><tr><td>",
        f"<span style='font-size:16px;font-weight:700;color:#f5f3ff'>上下文已用　{context_fn(s)}</span>"
        f"　<span style='color:{health_color};font-weight:600;font-size:12px'>● {health_tag}</span><br>",
        f"<span style='color:#aba6c2;font-size:12px'>{compact_fn(s.ctx)} / {compact_fn(s.capacity)} Token"
        f"　·　压缩 {s.compact} 次　·　{s.turns} 轮对话</span>",
        f"<div style='margin:6px 0 4px 0'>{meter_bar(ratio or 0.0, health_color, 26)}</div>",
        f"<span style='color:#cfcbe0;font-size:12px'>{advice}</span>",
        "</td></tr></table>",
    ]

    html.append("<h4 style='margin:14px 0 6px 0;color:#e7e3f7'>✦ 上次压缩后的可见构成 · 字符占比</h4>")
    if parts_total:
        html.append("<table width='100%' cellspacing='0' cellpadding='4'>")
        for key, n in s.parts.most_common(12):
            name, color = PART_LABELS.get(key, (str(key), "#83b6fa"))
            share = n / parts_total
            html.append(
                f"<tr><td width='92' style='color:#dad6eb'>{escape(name)}</td>"
                f"<td width='50' align='right' style='color:{color};font-weight:600'>{share * 100:.1f}%</td>"
                f"<td style='padding:0 10px'>{meter_bar(share, color, 14)}</td>"
                f"<td width='72' align='right' style='color:#a49fb9;font-size:12px'>{n:,} 字</td></tr>"
            )
        html.append("</table>")
    else:
        html.append("<p style='color:#8f8ba1;font-size:12px;margin:4px 0'>暂无可见文本分段记录</p>")

    for heading, counts, bar_color in (
        ("⚙ 工具及技能引用 · 次数", s.tools, "#b896ff"),
        ("◈ 命令或参数提及的文件", s.files, "#55cba5"),
    ):
        html.append(f"<h4 style='margin:16px 0 6px 0;color:#e7e3f7'>{heading}</h4>")
        top = counts.most_common(20)
        if not top:
            html.append("<p style='color:#8f8ba1;font-size:12px;margin:4px 0'>暂无记录</p>")
            continue
        peak = max(n for _, n in top) or 1
        html.append("<table width='100%' cellspacing='0' cellpadding='3'>")
        for item_name, n in top:
            html.append(
                f"<tr><td style='color:#dad6eb'>{escape(str(item_name))}</td>"
                f"<td width='146' align='right' style='padding:0 8px'>{meter_bar(n / peak, bar_color, 10)}</td>"
                f"<td width='42' align='right' style='color:{bar_color};font-weight:600'>{n:,}</td></tr>"
            )
        html.append("</table>")

    html.append("<h4 style='margin:16px 0 6px 0;color:#e7e3f7'>◷ 请求历史 · 上下文与步进增量</h4>")
    if s.history:
        html.append(
            "<table width='100%' cellspacing='0' cellpadding='4' style='font-size:12px'>"
            "<tr style='color:#9c97b0;background:#1d1c27'><th align='left'>时间</th><th align='right'>上下文</th>"
            "<th align='right'>本步增量</th><th align='right'>累计 Token</th></tr>"
        )
        rows = list(s.history)
        for step, idx in enumerate(range(len(rows) - 1, -1, -1)):
            tm, ctx, total = rows[idx]
            prev_total = rows[idx - 1][2] if idx > 0 else 0
            delta = max(0, total - prev_total) if idx > 0 else total
            delta_color = "#ecae59" if delta >= 25000 else "#7ee6c4"
            row_bg = "background:#262433" if step % 2 == 1 else ""
            html.append(
                f"<tr style='{row_bg}'><td style='color:#b5b0c7'>{escape(tm)}</td>"
                f"<td align='right' style='color:#e6e3f5'>{compact_fn(ctx)}</td>"
                f"<td align='right' style='color:{delta_color};font-weight:600'>+{compact_fn(delta)}</td>"
                f"<td align='right' style='color:#cfcbe0'>{compact_fn(total)}</td></tr>"
            )
        html.append("</table>")
    else:
        html.append("<p style='color:#8f8ba1;font-size:12px;margin:4px 0'>暂无请求历史</p>")
    return "".join(html)


def format_daily_html(day, counts, sessions, titles, span_days, compact_fn, streak):
    today_val = counts.get(day, 0)
    weekday = WEEKDAYS[day.weekday()]
    lines = [
        f"<div style='margin-bottom:8px'>"
        f"<span style='font-size:15px;font-weight:700;color:#f5f3ff'>{day} ({weekday})</span>"
        f"　<span style='font-size:15px;font-weight:700;color:#7ee6c4'>{today_val:,} Token</span><br>"
        f"<span style='color:#9e99b5;font-size:12px'>连续活跃 {streak} 天</span></div>",
    ]

    contributors = []
    for key, row in sessions.items():
        n = row.day.get(day, 0)
        if n > 0:
            name = (titles.get(key) or key[:8]).split("\n")[0][:44]
            contributors.append((n, name, row.model))
    contributors.sort(reverse=True)
    if contributors:
        lines.append("<p style='margin:8px 0 4px 0;color:#e3dff5;font-weight:600;font-size:12px'>✦ 当日主要会话</p>")
        lines.append("<table width='100%' cellspacing='0' cellpadding='3' style='font-size:12px;margin-bottom:10px'>")
        for idx, (n, name, model) in enumerate(contributors[:5]):
            share = 100 * n / max(1, today_val)
            bg = "background:#262433" if idx % 2 == 1 else ""
            lines.append(
                f"<tr style='{bg}'><td style='color:#dad6eb'>{escape(name)} "
                f"<span style='color:#8e89a6'>({escape(model)})</span></td>"
                f"<td align='right' style='color:#c2a3ff;font-weight:600'>{compact_fn(n)}</td>"
                f"<td width='44' align='right' style='color:#9c97b0'>{share:.0f}%</td></tr>"
            )
        lines.append("</table>")

    lines.append(f"<p style='margin:8px 0 4px 0;color:#e3dff5;font-weight:600;font-size:12px'>◷ 近 {span_days} 天趋势</p>")
    window_days = [date.today() - timedelta(days=i) for i in range(span_days)]
    peak = max((counts.get(d, 0) for d in window_days), default=1) or 1
    lines.append("<table width='100%' cellspacing='0' cellpadding='3' style='font-size:12px'>")
    for d in window_days:
        n = counts.get(d, 0)
        mark = "color:#ffffff;font-weight:600" if d == day else "color:#b5b0c7"
        color = "#b896ff" if d == day else "#55cba5"
        row_bg = "background:#2b263d" if d == day else ""
        lines.append(
            f"<tr style='{row_bg}'><td width='112' style='{mark}'>{d} {WEEKDAYS[d.weekday()]}</td>"
            f"<td style='padding:0 8px'>{meter_bar(n / peak if n else 0.0, color, 14)}</td>"
            f"<td width='64' align='right' style='{mark}'>{compact_fn(n)}</td></tr>"
        )
    lines.append("</table>")
    return "".join(lines)


class Selector(QComboBox):
    def paintEvent(self, event):
        super().paintEvent(event)
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(QColor("#b8b2cf"), 1.5))
        x, y = self.width() - 16, self.height() // 2
        p.drawLine(x - 4, y - 2, x, y + 2)
        p.drawLine(x, y + 2, x + 4, y - 2)
        p.end()


class ToggleSwitch(QWidget):
    """Crisp pill toggle switch paired with a text label."""
    def __init__(self, text, checked=False, on_toggled=None):
        super().__init__()
        self._checked = bool(checked)
        self._on_toggled = on_toggled
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedHeight(28)
        row = QHBoxLayout(self)
        row.setContentsMargins(2, 0, 2, 0)
        row.setSpacing(10)
        lbl = label(text)
        lbl.setStyleSheet("color:#e5e2f2")
        row.addWidget(lbl, 1)
        self._pill = _SwitchTrack(self._checked)
        row.addWidget(self._pill)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton and self.rect().contains(event.position().toPoint()):
            self._checked = not self._checked
            self._pill.set_checked(self._checked)
            if self._on_toggled:
                self._on_toggled(self._checked)
        super().mouseReleaseEvent(event)


class _SwitchTrack(QWidget):
    def __init__(self, checked):
        super().__init__()
        self._checked = bool(checked)
        self.setFixedSize(36, 20)

    def set_checked(self, value):
        self._checked = bool(value)
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        if self._checked:
            p.setPen(QPen(QColor("#b896ff"), 1))
            p.setBrush(QColor("#7e5ce0"))
        else:
            p.setPen(QPen(QColor("#4a4563"), 1))
            p.setBrush(QColor("#2b2938"))
        p.drawRoundedRect(0.5, 0.5, self.width() - 1, self.height() - 1, 9.5, 9.5)
        knob_x = self.width() - 17.5 if self._checked else 2.5
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#ffffff" if self._checked else "#9f99b8"))
        p.drawEllipse(int(knob_x), 2, 16, 16)
        p.end()


def card(parent):
    frame = QFrame()
    frame.setObjectName("card")
    parent.addWidget(frame)
    layout = QVBoxLayout(frame)
    layout.setContentsMargins(15, 12, 15, 12)
    layout.setSpacing(8)
    return layout


class Overview(QWidget):
    def __init__(self, open_chat, copy_summary=None):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 6, 0, 0)
        layout.setSpacing(9)

        meters = card(layout)
        header = QHBoxLayout()
        header.setSpacing(8)
        self.model = label("", "strong")
        self.activity = label("", "muted")
        self.state = label("", "status")
        header.addWidget(self.model)
        header.addWidget(self.activity, 1)
        header.addWidget(self.state)
        meters.addLayout(header)
        self.rows = []
        for _ in range(3):
            name, value, detail = label(), label("", "strong"), label("", "muted")
            line = QHBoxLayout()
            name.setFixedWidth(84)
            line.addWidget(name)
            line.addWidget(value)
            line.addStretch()
            line.addWidget(detail)
            meters.addLayout(line)
            bar = QProgressBar()
            bar.setTextVisible(False)
            bar.setFixedHeight(7)
            bar.setRange(0, 1000)
            meters.addWidget(bar)
            self.rows.append((name, value, detail, bar))

        stats = card(layout)
        total_row = QHBoxLayout()
        self.total = label("", "strong")
        total_row.addWidget(self.total)
        total_row.addStretch()
        self.copy_btn = QPushButton("复制摘要")
        self.copy_btn.setObjectName("link")
        self.copy_btn.setToolTip("复制当前会话与额度摘要到剪贴板")
        if copy_summary:
            self.copy_btn.clicked.connect(copy_summary)
        else:
            self.copy_btn.hide()
        total_row.addWidget(self.copy_btn)
        stats.addLayout(total_row)

        self.today_note = label("", "muted")
        stats.addWidget(self.today_note)

        grid = QGridLayout()
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(8)
        self.values = []
        metric_specs = (
            ("输入", "#e6e3f5"),
            ("输出", "#e6e3f5"),
            ("缓存命中", "#7ee6c4"),
            ("推理", "#d5beff"),
            ("本轮新增", "#cbb4ff"),
            ("平均输出", "#8ec0ff"),
        )
        for i, (name, accent) in enumerate(metric_specs):
            tile = QFrame()
            tile.setObjectName("metricTile")
            tv = QVBoxLayout(tile)
            tv.setContentsMargins(10, 8, 10, 8)
            tv.setSpacing(2)
            tv.addWidget(label(name, "muted"))
            value = label("—", "metricValue")
            value.setStyleSheet(f"color:{accent};font-size:15px;font-weight:700")
            tv.addWidget(value)
            grid.addWidget(tile, i // 3, i % 3)
            self.values.append(value)
            grid.setColumnStretch(i % 3, 1)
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
        for title, obj_name, name_color in (("你", "bubbleUser", "#9cc4fc"), ("Codex", "bubbleCodex", "#86dfbd")):
            bubble = QFrame()
            bubble.setObjectName(obj_name)
            bl = QHBoxLayout(bubble)
            bl.setContentsMargins(10, 8, 10, 8)
            bl.setSpacing(8)
            name = label(title, "muted")
            name.setStyleSheet(f"color:{name_color};font-weight:600;font-size:12px")
            name.setFixedWidth(44)
            bl.addWidget(name, 0, Qt.AlignTop)
            text = label()
            text.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
            text.setAlignment(Qt.AlignTop | Qt.AlignLeft)
            text.setFixedHeight(text.fontMetrics().lineSpacing() * (2 if title == "你" else 3) + 3)
            text.setTextInteractionFlags(Qt.TextSelectableByMouse)
            self.preview.append(text)
            bl.addWidget(text, 1)
            recent.addWidget(bubble)
        self.summary = ["—", "—"]
        layout.addStretch()

    def flash_copied(self):
        self.copy_btn.setText("已复制 ✓")
        QTimer.singleShot(1800, lambda: self.copy_btn.setText("复制摘要"))

    def summarize(self, messages):
        user = next((i for i in range(len(messages) - 1, -1, -1) if messages[i][0] == "你"), -1)
        answer = next((m[2] for m in reversed(messages[user + 1:]) if m[0] != "你"), "—")
        self.summary = [messages[user][2] if user >= 0 else "—", answer]
        self.fit()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.fit()

    def fit(self):
        for item, text, limit in zip(self.preview, self.summary, (2, 3)):
            metrics = item.fontMetrics()
            room = max(40, item.width() - 3)
            rest = " ".join(text[:1000].split())
            lines = []
            for _ in range(limit - 1):
                if metrics.horizontalAdvance(rest) <= room:
                    break
                lo, hi = 1, len(rest)
                while hi - lo > 1:
                    mid = (lo + hi) // 2
                    if metrics.horizontalAdvance(rest[:mid]) <= room:
                        lo = mid
                    else:
                        hi = mid
                lines.append(rest[:lo])
                rest = rest[lo:].lstrip()
            lines.append(metrics.elidedText(rest, Qt.ElideRight, room))
            item.setText("\n".join(lines))

    def refresh(self, s, a, b, state, compact, turn, today_total=0, streak=0):
        self.model.setText(s.model)
        meta_bits = []
        if s.turns:
            meta_bits.append(f"{s.turns} 轮")
        if state == "思考中":
            el = s.elapsed()
            if el >= 1:
                meta_bits.append(f"耗时 {format_duration(el)}")
            if s.last_tool:
                meta_bits.append(s.last_tool[:18])
        elif state == "等待确认" and s.pending_tool:
            meta_bits.append(s.pending_tool)
        elif s.last_tool:
            meta_bits.append("最近 " + s.last_tool[:18])
        self.activity.setText(" · ".join(meta_bits))

        icon, fg, bg, border = {
            "思考中": ("✦ ", "#dcc7ff", "#31264a", "#5c478f"),
            "等待确认": ("! ", "#ffd080", "#45331d", "#825d2d"),
            "已完成": ("✓ ", "#8ae6c6", "#1d3832", "#31695c"),
            "已中止": ("× ", "#f7a1a8", "#45242b", "#7a3b47"),
        }.get(state, ("", "#b4b0c4", "#2a2838", "#413d54"))
        self.state.setText(icon + state)
        self.state.setStyleSheet(
            f"color:{fg};background:{bg};border:1px solid {border};"
            "padding:2px 10px;border-radius:10px;font-size:12px;font-weight:600"
        )

        for i, (data, widgets) in enumerate(zip(usage_rows(s, a, b), self.rows)):
            name, value, detail, bar = widgets
            title, percent, info, fraction = data
            name.setText(title)
            value.setText(percent)
            detail.setText(info)
            if i == 2:
                if fraction is not None and fraction >= .92:
                    grad = "qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #f07178,stop:1 #ff9a9e)"
                elif fraction is not None and fraction >= .80:
                    grad = "qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #e8a54d,stop:1 #f7c97e)"
                else:
                    grad = "qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #73a8f7,stop:1 #b896ff)"
            else:
                if fraction is not None and fraction < .15:
                    grad = "qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #f07178,stop:1 #ff9a9e)"
                elif fraction is not None and fraction < .35:
                    grad = "qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #e8a54d,stop:1 #f7c97e)"
                else:
                    grad = "qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #45bd99,stop:1 #87e5c5)"
            bar.setStyleSheet(
                "QProgressBar{background:#333042;border:0;border-radius:3px}"
                "QProgressBar::chunk{border-radius:3px;background:" + grad + "}"
            )
            bar.setValue(round(1000 * min(1, max(0, fraction or 0))))

        self.total.setText(f"会话累计   {compact(s.total)} Token")
        usage = s.info.get("total_token_usage") or {}
        inputs, outputs = usage.get("input_tokens", 0), usage.get("output_tokens", 0)
        cached = usage.get("cached_input_tokens", 0)
        hit = cached / inputs if inputs else None
        speed = max(0, outputs - s.output) / s.seconds if s.seconds else None

        notes = []
        if today_total:
            notes.append(f"今日总计 {compact(today_total)}")
        if cached:
            notes.append(f"缓存节省 {compact(cached)}")
        if streak >= 2:
            notes.append(f"连续活跃 {streak} 天")
        self.today_note.setText("   ·   ".join(notes))
        self.today_note.setVisible(bool(notes))

        values = (
            compact(inputs),
            compact(outputs),
            f"{hit:.1%}" if hit is not None else "—",
            compact(usage.get("reasoning_output_tokens", 0)),
            "+" + compact(s.turn),
            f"{speed:.1f} tok/s" if speed is not None else "—",
        )
        for widget, value in zip(self.values, values):
            widget.setText(value)
        if cached:
            self.values[2].setToolTip(f"已命中缓存输入 {cached:,} Token")
        self.values[-2].setToolTip(turn(s))


class Conversation(QWidget):
    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 8, 0, 0)
        layout.setSpacing(8)
        row = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText("搜索当前会话（自动高亮匹配词）")
        self.search.setClearButtonEnabled(True)
        self.count = label("", "muted")
        row.addWidget(self.search, 1)
        row.addWidget(self.count)
        layout.addLayout(row)

        tools = QHBoxLayout()
        tools.setSpacing(6)
        self.role_filter = "all"
        self.filter_buttons = {}
        for key, title in (("all", "全部"), ("no_progress", "隐藏进度"), ("你", "只看你"), ("Codex", "只看 Codex")):
            btn = QPushButton(title)
            btn.setObjectName("pill")
            btn.setCheckable(True)
            btn.setChecked(key == "all")
            btn.clicked.connect(lambda checked=False, k=key: self.set_filter(k))
            tools.addWidget(btn)
            self.filter_buttons[key] = btn
        tools.addStretch()
        self.copy_btn = QPushButton("复制")
        self.copy_btn.setObjectName("link")
        self.copy_btn.setToolTip("以 Markdown 复制当前筛选出的对话")
        self.copy_btn.clicked.connect(self.copy_markdown)
        self.export_btn = QPushButton("导出 .md")
        self.export_btn.setObjectName("link")
        self.export_btn.setToolTip("保存当前筛选出的对话为 Markdown 文件")
        self.export_btn.clicked.connect(self.export_markdown)
        tools.addWidget(self.copy_btn)
        tools.addWidget(self.export_btn)
        layout.addLayout(tools)

        self.body = QTextBrowser()
        self.body.setOpenLinks(False)
        self.body.document().setDocumentMargin(14)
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

    def set_filter(self, key):
        self.role_filter = key
        for k, btn in self.filter_buttons.items():
            btn.setChecked(k == key)
        self.display(True)

    def filtered_messages(self):
        query = self.search.text().strip().casefold()
        result = []
        for msg in self.messages:
            who, _, text = msg
            if self.role_filter == "no_progress" and who == "进度":
                continue
            if self.role_filter in ("你", "Codex") and who != self.role_filter:
                continue
            if query and query not in text.casefold():
                continue
            result.append(msg)
        return result

    def to_markdown(self):
        blocks = [f"### {who} ({at})\n\n{text}" for who, at, text in self.filtered_messages()]
        return "\n\n---\n\n".join(blocks)

    def copy_markdown(self):
        md = self.to_markdown()
        if not md:
            return
        app = QApplication.instance()
        if app:
            app.clipboard().setText(md)
            self.copy_btn.setText("已复制 ✓")
            QTimer.singleShot(1600, lambda: self.copy_btn.setText("复制"))

    def export_markdown(self):
        md = self.to_markdown()
        if not md:
            return
        path = QFileDialog.getSaveFileName(self, "导出对话记录", "codex-chat.md", "Markdown (*.md)")[0]
        if path:
            if not path.lower().endswith(".md"):
                path += ".md"
            with open(path, "w", encoding="utf8") as fp:
                fp.write(md)

    def range_changed(self, low, high):
        if self.follow and self.isVisible():
            self.to_end.start(0)

    def scrolled(self, value):
        self.follow = value >= self.body.verticalScrollBar().maximum() - 10
        if not self.follow:
            self.to_end.stop()

    def scroll_latest(self):
        self.body.document().documentLayout().documentSize()
        scroll = self.body.verticalScrollBar()
        scroll.setValue(scroll.maximum())

    def showEvent(self, event):
        super().showEvent(event)
        if self.follow:
            self.to_end.start(0)

    def hideEvent(self, event):
        scroll = self.body.verticalScrollBar()
        self.follow = scroll.value() >= scroll.maximum() - 10
        super().hideEvent(event)

    def display(self, reset=False):
        query = self.search.text().strip()
        scroll = self.body.verticalScrollBar()
        old = scroll.value()
        end = reset or old >= scroll.maximum() - 10
        items = self.filtered_messages()
        blocks = []
        style_map = {
            "你": ("#9cc4fc", "#1e2434"),
            "Codex": ("#86dfbd", "#1d2b29"),
            "进度": ("#b8b3cc", "#262432"),
        }
        for who, at, text in items:
            color, bg = style_map[who]
            content = highlight_text(text, query)
            blocks.append(
                f'<table width="100%" cellspacing="0" cellpadding="9" style="margin-bottom:8px;background:{bg}">'
                f'<tr><td width="3" style="background:{color};padding:0"></td>'
                f'<td style="padding:8px 11px">'
                f'<div style="margin-bottom:4px"><b style="color:{color}">{who}</b>'
                f'　<span style="color:#9691ad;font-size:11px">{at}</span></div>'
                f'<div style="line-height:150%;color:#ece9f6;white-space:pre-wrap">{content}</div>'
                f'</td></tr></table>'
            )
        self.count.setText(f"{len(blocks)} 条")
        empty = "没有匹配的消息" if (query or self.role_filter != "all") else "暂无可显示的对话"
        self.body.setHtml("".join(blocks) or f"<p style='color:#9e99b3'>{empty}</p>")
        scroll.setValue(scroll.maximum() if end else old)
        self.follow = end
        if end and self.isVisible():
            self.to_end.start(0)
