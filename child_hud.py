"""Per-pixel Windows child surfaces, attached directly to the Codex client."""
import ctypes as ct
from ctypes import wintypes as wt
import time, math, random
import win32gui as w, win32con as c, win32api
from PySide6.QtCore import Qt, QRectF, QPointF, QTimer
from PySide6.QtGui import (
    QImage, QPainter, QColor, QFont, QPen, QFontMetricsF, QPainterPath, QLinearGradient,
)

u = ct.WinDLL('user32', use_last_error=True)
g = ct.WinDLL('gdi32', use_last_error=True)
H = wt.HANDLE
g.SetDIBitsToDevice.argtypes = [H, ct.c_int, ct.c_int, wt.DWORD, wt.DWORD, ct.c_int, ct.c_int, wt.UINT, wt.UINT, H, H, wt.UINT]
u.GetDpiForWindow.argtypes = [H]

CARD_HEIGHT = 218


def paint_bitmap(dc, img):
    width, height = img.width(), img.height()
    info = (ct.c_int32 * 10)(40, width, -height, 0x200001)
    buf = bytes(img.constBits())
    g.SetDIBitsToDevice(dc, 0, 0, width, height, 0, 0, 0, height, buf, ct.byref(info), 0)


class Layer:
    def __init__(self, host, name, callback):
        self.host = host
        self.name = name
        self.callback = callback
        self.key = self.geom = self.image = None
        self.visible = False
        cls = w.WNDCLASS()
        cls.lpszClassName = 'ObserverLayer' + name + str(id(self))
        cls.hInstance = win32api.GetModuleHandle(None)
        cls.lpfnWndProc = self.message
        cls.hCursor = w.LoadCursor(0, c.IDC_HAND)
        self.cls = cls
        w.RegisterClass(cls)
        self.h = w.CreateWindowEx(
            c.WS_EX_LAYERED | c.WS_EX_NOACTIVATE, cls.lpszClassName,
            'Codex Observer - ' + name, c.WS_CHILD | c.WS_CLIPSIBLINGS,
            0, 0, 1, 1, host, 0, cls.hInstance, None,
        )
        w.SetLayeredWindowAttributes(self.h, 0x191819, 255, 3)

    def message(self, h, msg, wp, lp):
        if msg == c.WM_ERASEBKGND:
            return 1
        if msg == c.WM_PAINT:
            dc, ps = w.BeginPaint(h)
            try:
                if self.image is not None:
                    paint_bitmap(dc, self.image)
            finally:
                w.EndPaint(h, ps)
            return 0
        if msg == c.WM_MOUSEACTIVATE:
            return c.MA_NOACTIVATE
        if msg in (c.WM_LBUTTONDOWN, c.WM_LBUTTONUP, c.WM_MOUSEMOVE, c.WM_RBUTTONUP, c.WM_CAPTURECHANGED):
            self.callback(self.name, h, msg, wp, lp)
            return 0
        return w.DefWindowProc(h, msg, wp, lp)

    def place(self, x, y, width, height, key, draw):
        if not w.IsWindow(self.h):
            return
        rect = (x, y, width, height)
        dirty = (width, height, key) != self.key
        if dirty:
            im = QImage(width, height, QImage.Format_ARGB32_Premultiplied)
            im.fill(QColor('#191819'))
            p = QPainter(im)
            p.setRenderHint(QPainter.Antialiasing)
            p.setRenderHint(QPainter.SmoothPixmapTransform)
            try:
                draw(p)
            finally:
                p.end()
            self.image = im
            self.key = (width, height, key)
        if not self.visible or self.geom != rect:
            w.SetWindowPos(self.h, 0, *rect, c.SWP_NOACTIVATE | c.SWP_SHOWWINDOW)
            self.geom = rect
            self.visible = True
        if dirty:
            w.InvalidateRect(self.h, None, False)
            w.UpdateWindow(self.h)

    def hide(self):
        if self.visible and w.IsWindow(self.h):
            w.ShowWindow(self.h, 0)
        self.visible = False

    def destroy(self):
        if w.IsWindow(self.h):
            w.DestroyWindow(self.h)


def font(px, bold=False):
    f = QFont("Microsoft YaHei UI")
    f.setPixelSize(px)
    f.setBold(bold)
    return f


def card(p, width, height, scale, fill, border, accent=None):
    p.setPen(QPen(QColor(border), 1))
    p.setBrush(QColor(fill))
    r = min(height / 2, 13 * scale)
    p.drawRoundedRect(QRectF(.5, .5, width - 1, height - 1), r, r)
    if accent:
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(accent))
        p.drawRoundedRect(QRectF(4 * scale, 10 * scale, 3 * scale, max(8 * scale, height - 20 * scale)), 1.5 * scale, 1.5 * scale)


def draw_strip(p, W, H, scale, values, bg, hover, active=False, pulse=0.0):
    base = QColor(*bg)
    dark = base.lightness() < 136
    fg = QColor('#dce0e6' if dark else '#3c4046')
    dim = QColor('#a6acb8' if dark else '#656b74')
    faint = QColor(255, 255, 255, 45) if dark else QColor(0, 0, 0, 40)
    p.fillRect(0, 0, W, H, base)
    if hover:
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(255, 255, 255, 18) if dark else QColor(0, 0, 0, 12))
        p.drawRoundedRect(QRectF(0, 0, W, H), 7 * scale, 7 * scale)
    p.scale(scale, scale)
    h = H / scale
    x = 0
    for index, item in enumerate(values):
        label, value, progress = item[0], item[1], item[2]
        low = item[3] if len(item) > 3 else False
        size = {'上下文': 116, 'Token': 110, '5h': 76, '每周': 86}[label]
        if index:
            p.setPen(faint)
            p.drawLine(x, round(h / 2) - 5, x, round(h / 2) + 5)
        if index == 0:
            pct = progress or 0
            if pct >= .92:
                accent = QColor('#f07178' if dark else '#c43640')
            elif pct >= .8:
                accent = QColor('#f1b562' if dark else '#9e5705')
            elif active:
                accent = QColor('#b896ff' if dark else '#7048d6')
            else:
                accent = QColor('#55cba5' if dark else '#119570') if pct > 0 else dim
            a = QRectF(8, h / 2 - 5.5, 11, 11)
            p.setPen(QPen(faint, 1.7))
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(a)
            p.setPen(QPen(accent, 1.8, Qt.SolidLine, Qt.RoundCap))
            start_angle = round((90 - (pulse * 360 if active else 0)) * 16)
            span = -round(5760 * min(1, max(0.18 if active and pct < .18 else 0, pct)))
            p.drawArc(a, start_angle, span)
        p.setFont(font(12))
        p.setPen(dim)
        p.drawText(QRectF(x + (25 if index == 0 else 11), 0, 42, h), Qt.AlignVCenter, label)
        if index == 0 and (progress or 0) >= .8:
            val_color = accent
        elif low:
            val_color = QColor('#f1b562' if dark else '#9e5705')
        else:
            val_color = fg
        p.setPen(val_color)
        p.drawText(QRectF(x + 20, 0, size - 31, h), Qt.AlignRight | Qt.AlignVCenter, value)
        x += size


def palette(dark):
    return (
        ("#1f1e29", "#4a4361", "#f4f3fa", "#a5a0ba", "#373447", "#55cba5", "#ecae59", "#83b6fa", "#b896ff", "#f07178")
        if dark else
        ("#fdfcff", "#d9d3eb", "#22212b", "#656175", "#eae7f4", "#119570", "#b96b13", "#387bce", "#7851d8", "#c93b4b")
    )


def format_duration(seconds):
    sec = max(0, int(round(seconds)))
    if sec >= 3600:
        return f"{sec // 3600}h{(sec % 3600) // 60:02}m"
    if sec >= 60:
        return f"{sec // 60}m{sec % 60:02}s"
    return f"{sec}s"


def usage_rows(s, a, b):
    import observer as ui

    def quota(label, w_item):
        if not w_item:
            return (label, "—", "暂无数据", None)
        if w_item[1] and w_item[1] <= time.time():
            return (label, "—", "等待更新", None)
        m = math.ceil((w_item[1] - time.time()) / 60)
        if m >= 1440:
            period = f"{m // 1440} 天 {m % 1440 // 60} 小时"
        elif m >= 60:
            period = f"{m // 60} 小时 {m % 60} 分"
        else:
            period = f"{m} 分钟"
        return (label, ui.left(w_item), period + "后重置" if w_item[1] else "重置时间未知", w_item[0] / 100)

    ctx = s.ctx / s.capacity if s.capacity else None
    return (
        quota("5 小时剩余", a),
        quota("每周剩余", b),
        ("上下文已用", ui.context(s), f"{ui.compact(s.ctx)} / {ui.compact(s.capacity)}" if s.capacity else "暂无数据", ctx),
    )


def draw_usage(p, scale, rows, total, dark, meta=None):
    bg, edge, fg, dim, track, green, amber, blue, lavender, coral = palette(dark)
    meta = meta or {}
    p.scale(scale, scale)
    card(p, 324, CARD_HEIGHT, 1, bg, edge)

    def label(x, y, width, text, color, size=13, bold=False, right=False):
        p.setFont(font(size, bold))
        p.setPen(QColor(color))
        align = Qt.AlignRight if right else Qt.AlignLeft
        p.drawText(QRectF(x, y, width, 20), align | Qt.AlignVCenter, text)

    model = meta.get("model") or "Codex"
    status = meta.get("status") or "待机"
    status_note = meta.get("status_note") or status
    status_color = {
        "思考中": lavender,
        "等待确认": amber,
        "已完成": green,
        "已中止": coral,
    }.get(status, dim)

    label(18, 10, 155, model[:22], dim, 12, True)
    pill_font = font(11, True)
    p.setFont(pill_font)
    pill_w = min(132, math.ceil(QFontMetricsF(pill_font).horizontalAdvance(status_note)) + 16)
    pill_rect = QRectF(306 - pill_w, 10, pill_w, 20)
    pill_bg = QColor(status_color)
    pill_bg.setAlpha(44 if dark else 30)
    p.setPen(QPen(QColor(status_color), 0.9))
    p.setBrush(pill_bg)
    p.drawRoundedRect(pill_rect, 10, 10)
    p.setPen(QColor(status_color))
    p.drawText(pill_rect, Qt.AlignCenter, status_note)

    for k, (name, value, info, fraction) in enumerate(rows):
        y = 35 + k * 42
        if k == 2:
            tint = coral if fraction is not None and fraction >= .92 else amber if fraction is not None and fraction >= .80 else blue
            tint_end = lavender if tint == blue else tint
        else:
            tint = coral if fraction is not None and fraction < .15 else amber if fraction is not None and fraction < .35 else green
            tint_end = "#83dfbb" if tint == green and dark else tint
        label(18, y, 78, name, fg, 12)
        label(95, y, 60, value, fg, 13, True)
        label(155, y, 151, info, dim, 11, right=True)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(track))
        p.drawRoundedRect(QRectF(18, y + 24, 288, 6), 3, 3)
        if fraction is not None and fraction > 0:
            bar_w = max(4, 288 * min(1, fraction))
            grad = QLinearGradient(18, 0, 18 + bar_w, 0)
            grad.setColorAt(0, QColor(tint))
            grad.setColorAt(1, QColor(tint_end))
            p.setBrush(grad)
            p.drawRoundedRect(QRectF(18, y + 24, bar_w, 6), 3, 3)

    p.setPen(QColor(track))
    p.drawLine(18, 161, 306, 161)

    cache_text = meta.get("cache") or ""
    today_text = meta.get("today") or ""
    extra_text = meta.get("extra") or ""

    label(18, 168, 72, "会话累计", dim, 12)
    label(84, 168, 106, total + " T", fg, 12, True)
    if cache_text:
        label(190, 168, 116, cache_text, green, 11, True, right=True)

    if today_text or extra_text:
        if today_text:
            label(18, 190, 150, today_text, dim, 11)
        if extra_text:
            label(166, 190, 140, extra_text, dim, 11, right=True)
    else:
        label(18, 190, 288, "右键龙娘可展开详情与聊天搜索", dim, 11)


def dock_after_drag(W, B, pet, dpi):
    """Prefer the bottom when released near it and otherwise dock to a side."""
    x, y, n, _ = pet
    dx, dy = max(0, W - n), max(0, B - n)
    x, y = min(dx, max(0, x)), min(dy, max(0, y))
    side = "left" if 2 * x < dx else "right"
    if dy - y <= max(round(36 * dpi), round(n * .25)):
        side = "bottom"
    return dict(side=side, x=x / max(1, dx), y=y / max(1, dy))


def dock_position(W, B, n, cfg):
    if cfg["side"] == "bottom":
        return round((W - n) * cfg.get("x", .5)), B - n
    return (0 if cfg["side"] == "left" else W - n), int((B - n) * cfg.get("y", 1))


def facing(cfg):
    if cfg["side"] == "bottom":
        return -1 if cfg.get("x", .5) < .5 else 1
    return -1 if cfg["side"] == "left" else 1


def bubble_rect(W, B, pet, dpi, content_height=CARD_HEIGHT):
    """Choose the side using the full usage card, even for one-line captions."""
    x, y, n, _ = pet
    gap = round(8 * dpi)
    scale = min(dpi, (W - 2 * gap) / 324, (B - 2 * gap) / CARD_HEIGHT)
    width, full = round(324 * scale), round(CARD_HEIGHT * scale)
    height = round(content_height * scale)
    fraction = max(0, min(1, x / max(1, W - n)))
    bx = gap + round((W - width - 2 * gap) * fraction)
    if y >= full + 2 * gap:
        by = y - gap - height
    elif B - y - n >= full + 2 * gap:
        by = y + n + gap
    elif x >= width + 2 * gap or W - x - n >= width + 2 * gap:
        bx = x - width - gap if x >= W - x - n else x + n + gap
        by = max(gap, min(B - full - gap, y))
    else:
        by = B - gap - height if y + n / 2 < B / 2 else gap + full - height
    return bx, by, width, height, scale


def sample_color(pos):
    """A pixel may be unavailable during a display transition. Keep the last color."""
    try:
        dc = w.GetDC(0)
        try:
            return w.GetPixel(dc, *pos)
        finally:
            w.ReleaseDC(0, dc)
    except w.error:
        return None


def cursor_pos():
    """Return cursor coordinates or None when desktop input is restricted (e.g. lockscreen/UAC)."""
    try:
        return w.GetCursorPos()
    except w.error:
        return None


def window_at(pos):
    if pos is None:
        return 0
    try:
        return w.WindowFromPoint(pos)
    except w.error:
        return 0


TAIL_SIZE = 10


def speech_bubble_metrics(txt):
    """Compute snug logical (text, body_w, body_h, flags) for a cute speech bubble."""
    flags = Qt.AlignCenter | Qt.TextWrapAnywhere
    metrics = QFontMetricsF(font(13))
    max_text_w = 252
    lines = txt.split("\n")
    single_w = max((metrics.horizontalAdvance(line) for line in lines), default=0.0)
    text_w = max(84, min(max_text_w, math.ceil(single_w) + 6))
    rect = QRectF(0, 0, text_w, 176)

    def measure(s):
        return math.ceil(metrics.boundingRect(rect, flags, s).height()) + 24

    body_h = measure(txt)
    if body_h > 184:
        lo, hi = 0, len(txt)
        while hi - lo > 1:
            mid = (lo + hi) // 2
            if measure(txt[:mid] + "…") <= 184:
                lo = mid
            else:
                hi = mid
        txt = txt[:lo] + "…"
        body_h = measure(txt)
    body_w = max(134, min(308, text_w + 46))
    return txt, body_w, max(46, body_h), flags


def speech_bubble_rect(W, B, pet, dpi, body_w, body_h):
    """Position a snug speech bubble with its tail aimed at the dragon girl."""
    x, y, n, _ = pet
    gap = round(6 * dpi)
    scale = min(dpi, (W - 2 * gap) / max(1, body_w + TAIL_SIZE), (B - 2 * gap) / max(1, body_h + TAIL_SIZE))
    pet_cx = x + n * 0.5
    pet_cy = y + n * 0.45

    if y >= round((body_h + TAIL_SIZE) * scale) + 2 * gap:
        tail_dir = "down"
        w_px, h_px = round(body_w * scale), round((body_h + TAIL_SIZE) * scale)
        bx = max(gap, min(W - w_px - gap, round(pet_cx - w_px * 0.5)))
        by = y - gap - h_px + round(3 * scale)
        tail_pos = (pet_cx - bx) / max(0.01, scale)
    elif B - y - n >= round((body_h + TAIL_SIZE) * scale) + 2 * gap:
        tail_dir = "up"
        w_px, h_px = round(body_w * scale), round((body_h + TAIL_SIZE) * scale)
        bx = max(gap, min(W - w_px - gap, round(pet_cx - w_px * 0.5)))
        by = y + n + gap - round(3 * scale)
        tail_pos = (pet_cx - bx) / max(0.01, scale)
    elif x >= round((body_w + TAIL_SIZE) * scale) + 2 * gap:
        tail_dir = "right"
        w_px, h_px = round((body_w + TAIL_SIZE) * scale), round(body_h * scale)
        bx = x - gap - w_px
        by = max(gap, min(B - h_px - gap, round(pet_cy - h_px * 0.5)))
        tail_pos = (pet_cy - by) / max(0.01, scale)
    elif W - x - n >= round((body_w + TAIL_SIZE) * scale) + 2 * gap:
        tail_dir = "left"
        w_px, h_px = round((body_w + TAIL_SIZE) * scale), round(body_h * scale)
        bx = x + n + gap
        by = max(gap, min(B - h_px - gap, round(pet_cy - h_px * 0.5)))
        tail_pos = (pet_cy - by) / max(0.01, scale)
    else:
        tail_dir = "down"
        w_px, h_px = round(body_w * scale), round((body_h + TAIL_SIZE) * scale)
        bx = max(gap, min(W - w_px - gap, round(pet_cx - w_px * 0.5)))
        by = max(gap, min(B - h_px - gap, y - gap - h_px))
        tail_pos = (pet_cx - bx) / max(0.01, scale)
    return bx, by, w_px, h_px, scale, tail_dir, tail_pos


def draw_speech_bubble(p, body_w, body_h, scale, tail_dir, tail_pos, bg, edge, fg, accent, mood, txt, flags):
    """Draw a plump, seamless anime-style speech bubble with a curved pointer tail."""
    p.scale(scale, scale)
    bx = TAIL_SIZE if tail_dir == "left" else 0.0
    by = TAIL_SIZE if tail_dir == "up" else 0.0
    x0, y0 = bx + 1.0, by + 1.0
    x1, y1 = bx + body_w - 1.0, by + body_h - 1.0
    r = min(17.0, (body_h - 2.0) / 2.0)

    path = QPainterPath()
    if tail_dir == "down":
        tx = max(x0 + r + 10.0, min(x1 - r - 10.0, tail_pos))
        path.moveTo(x0 + r, y0)
        path.lineTo(x1 - r, y0)
        path.arcTo(QRectF(x1 - 2 * r, y0, 2 * r, 2 * r), 90, -90)
        path.lineTo(x1, y1 - r)
        path.arcTo(QRectF(x1 - 2 * r, y1 - 2 * r, 2 * r, 2 * r), 0, -90)
        path.lineTo(tx + 8.5, y1)
        path.quadTo(tx + 3.0, y1 + TAIL_SIZE * 0.72, tx, y1 + TAIL_SIZE - 1.0)
        path.quadTo(tx - 3.0, y1 + TAIL_SIZE * 0.72, tx - 8.5, y1)
        path.lineTo(x0 + r, y1)
        path.arcTo(QRectF(x0, y1 - 2 * r, 2 * r, 2 * r), 270, -90)
        path.lineTo(x0, y0 + r)
        path.arcTo(QRectF(x0, y0, 2 * r, 2 * r), 180, -90)
    elif tail_dir == "up":
        tx = max(x0 + r + 10.0, min(x1 - r - 10.0, tail_pos))
        path.moveTo(x0 + r, y0)
        path.lineTo(tx - 8.5, y0)
        path.quadTo(tx - 3.0, y0 - TAIL_SIZE * 0.72, tx, y0 - TAIL_SIZE + 1.0)
        path.quadTo(tx + 3.0, y0 - TAIL_SIZE * 0.72, tx + 8.5, y0)
        path.lineTo(x1 - r, y0)
        path.arcTo(QRectF(x1 - 2 * r, y0, 2 * r, 2 * r), 90, -90)
        path.lineTo(x1, y1 - r)
        path.arcTo(QRectF(x1 - 2 * r, y1 - 2 * r, 2 * r, 2 * r), 0, -90)
        path.lineTo(x0 + r, y1)
        path.arcTo(QRectF(x0, y1 - 2 * r, 2 * r, 2 * r), 270, -90)
        path.lineTo(x0, y0 + r)
        path.arcTo(QRectF(x0, y0, 2 * r, 2 * r), 180, -90)
    elif tail_dir == "right":
        ty = max(y0 + r + 8.0, min(y1 - r - 8.0, tail_pos))
        path.moveTo(x0 + r, y0)
        path.lineTo(x1 - r, y0)
        path.arcTo(QRectF(x1 - 2 * r, y0, 2 * r, 2 * r), 90, -90)
        path.lineTo(x1, ty - 7.5)
        path.quadTo(x1 + TAIL_SIZE * 0.72, ty - 2.5, x1 + TAIL_SIZE - 1.0, ty)
        path.quadTo(x1 + TAIL_SIZE * 0.72, ty + 2.5, x1, ty + 7.5)
        path.lineTo(x1, y1 - r)
        path.arcTo(QRectF(x1 - 2 * r, y1 - 2 * r, 2 * r, 2 * r), 0, -90)
        path.lineTo(x0 + r, y1)
        path.arcTo(QRectF(x0, y1 - 2 * r, 2 * r, 2 * r), 270, -90)
        path.lineTo(x0, y0 + r)
        path.arcTo(QRectF(x0, y0, 2 * r, 2 * r), 180, -90)
    else:
        ty = max(y0 + r + 8.0, min(y1 - r - 8.0, tail_pos))
        path.moveTo(x0 + r, y0)
        path.lineTo(x1 - r, y0)
        path.arcTo(QRectF(x1 - 2 * r, y0, 2 * r, 2 * r), 90, -90)
        path.lineTo(x1, y1 - r)
        path.arcTo(QRectF(x1 - 2 * r, y1 - 2 * r, 2 * r, 2 * r), 0, -90)
        path.lineTo(x0 + r, y1)
        path.arcTo(QRectF(x0, y1 - 2 * r, 2 * r, 2 * r), 270, -90)
        path.lineTo(x0, ty + 7.5)
        path.quadTo(x0 - TAIL_SIZE * 0.72, ty + 2.5, x0 - TAIL_SIZE + 1.0, ty)
        path.quadTo(x0 - TAIL_SIZE * 0.72, ty - 2.5, x0, ty - 7.5)
        path.lineTo(x0, y0 + r)
        path.arcTo(QRectF(x0, y0, 2 * r, 2 * r), 180, -90)
    path.closeSubpath()

    border_col = QColor(accent if mood in ("love", "alert", "warn", "done") else edge)
    p.setPen(QPen(border_col, 1.4))
    p.setBrush(QColor(bg))
    p.drawPath(path)

    emblem_x = bx + 18.0
    emblem_y = by + body_h * 0.5
    if mood == "love":
        draw_heart(p, emblem_x, emblem_y, 5.4, accent)
    else:
        draw_sparkle(p, emblem_x, emblem_y, 5.2, accent)

    p.setFont(font(13))
    p.setPen(QColor(fg))
    p.drawText(QRectF(bx + 30.0, by, body_w - 42.0, body_h), flags, txt)


def caption_layout(txt):
    flags = Qt.AlignCenter | Qt.TextWrapAnywhere
    metrics = QFontMetricsF(font(13))
    rect = QRectF(0, 0, 280, CARD_HEIGHT)

    def measure(s):
        return math.ceil(metrics.boundingRect(rect, flags, s).height()) + 28

    height = measure(txt)
    if height > CARD_HEIGHT:
        lo, hi = 0, len(txt)
        while hi - lo > 1:
            mid = (lo + hi) // 2
            if measure(txt[:mid] + "…") <= CARD_HEIGHT:
                lo = mid
            else:
                hi = mid
        txt = txt[:lo] + "…"
        height = measure(txt)
    return txt, max(50, height), flags


def pet_motion(pose, now, tapped, landed=0.0, celebrate_at=0.0, hover=False, drag_tilt=0.0, animated=True, side="right"):
    """Compute edge-flush procedural transforms: (sx, sy, dy_frac, angle_deg).

    Keep idle, hover, chewing, and tap squish planted on the docked edge (dy == 0)
    so the sprite stays 0px flush against the Codex window border.
    """
    sx = sy = 1.0
    dy = 0.0
    angle = float(drag_tilt)

    if animated:
        if pose == 0:
            breath = 0.5 + 0.5 * math.sin(now * 2.3)
            sy -= 0.026 * breath
            sx += 0.012 * breath
        elif pose == 1:
            chew = abs(math.sin(now * 6.4))
            sy -= 0.052 * chew
            sx += 0.032 * chew
            if side == "bottom":
                angle += 2.0 * math.sin(now * 3.2)
        elif pose == 2:
            hop = abs(math.sin(now * 5.0)) ** 2
            dy -= 0.038 * hop
            sy -= 0.025 * (1.0 - hop)
            sx += 0.018 * (1.0 - hop)
            if side == "bottom":
                angle += 3.2 * math.sin(now * 10.0)
        elif pose == 3:
            dt = now - celebrate_at
            if 0 <= dt < 2.0:
                decay = 1.0 - dt / 2.0
                hop = abs(math.sin(dt * math.pi * 3.0))
                dy -= 0.045 * hop * decay
                sy -= 0.035 * (1.0 - hop) * decay
                sx += 0.025 * (1.0 - hop) * decay
                if side == "bottom":
                    angle += 3.5 * math.sin(dt * math.pi * 4.0) * decay
            else:
                breath = 0.5 + 0.5 * math.sin(now * 3.2)
                sy -= 0.030 * breath
                sx += 0.016 * breath

    if hover and abs(drag_tilt) < 0.1:
        sy = min(1.008, sy + 0.014)
        sx = max(0.985, sx - 0.008)

    dt_tap = now - tapped
    if 0 <= dt_tap < 0.34:
        p_t = dt_tap / 0.34
        decay = (1.0 - p_t) ** 1.4
        squish = abs(math.sin(p_t * math.pi * 2.0))
        sy *= 1.0 - 0.11 * squish * decay
        sx *= 1.0 + 0.06 * squish * decay
        if side == "bottom":
            angle += 4.2 * math.sin(p_t * math.tau) * decay

    dt_land = now - landed
    if 0 <= dt_land < 0.28:
        p_l = dt_land / 0.28
        decay = 1.0 - p_l
        squish = abs(math.sin(p_l * math.pi * 1.5))
        sy *= 1.0 - 0.08 * squish * decay
        sx *= 1.0 + 0.05 * squish * decay

    return round(sx, 3), round(sy, 3), round(dy, 3), round(angle, 2)


def draw_heart(p, cx, cy, r, color):
    path = QPainterPath()
    path.moveTo(cx, cy + r * 0.72)
    path.cubicTo(cx - r * 1.25, cy + r * 0.1, cx - r * 1.1, cy - r * 0.95, cx, cy - r * 0.28)
    path.cubicTo(cx + r * 1.1, cy - r * 0.95, cx + r * 1.25, cy + r * 0.1, cx, cy + r * 0.72)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(color))
    p.drawPath(path)


def draw_sparkle(p, cx, cy, r, color):
    path = QPainterPath()
    inner = r * 0.28
    pts = [
        QPointF(cx, cy - r), QPointF(cx + inner, cy - inner),
        QPointF(cx + r, cy), QPointF(cx + inner, cy + inner),
        QPointF(cx, cy + r), QPointF(cx - inner, cy + inner),
        QPointF(cx - r, cy), QPointF(cx - inner, cy - inner),
    ]
    path.moveTo(pts[0])
    for pt in pts[1:]:
        path.lineTo(pt)
    path.closeSubpath()
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(color))
    p.drawPath(path)


def draw_pet_fx(p, n, pose, now, particles, elapsed=0.0, animated=True):
    """Draw crisp vector sparkles, hearts, thinking timer, and approval badge."""
    if animated and pose == 1:
        for i, col in enumerate(("#c5a3ff", "#7ee6c4", "#e4c9ff")):
            phase = (now * 0.75 + i * 0.33) % 1.0
            cx = n * (0.72 + 0.07 * math.sin(phase * math.tau + i))
            cy = n * (0.28 - 0.20 * phase)
            scale_r = math.sin(phase * math.pi)
            if scale_r > 0.15:
                draw_sparkle(p, cx, cy, max(2.2, n * 0.042 * scale_r), col)

    for kind, x0, y0, vx, vy, born, life, color in particles:
        age = (now - born) / life
        if not 0.0 <= age < 1.0:
            continue
        ease = 1.0 - (1.0 - age) ** 2
        cx = n * (x0 + vx * ease)
        cy = n * (y0 + vy * ease)
        radius = n * (0.055 if kind == "heart" else 0.048) * math.sin(age * math.pi) ** 0.7
        if radius < 1.5:
            continue
        if kind == "heart":
            draw_heart(p, cx, cy, radius, color)
        else:
            draw_sparkle(p, cx, cy, radius, color)

    if pose == 2:
        pulse = 1.0 + (0.08 * math.sin(now * 8.0) if animated else 0.0)
        r = max(8.0, n * 0.115 * pulse)
        cx, cy = n - r - 3, r + 3
        p.setPen(QPen(QColor("#fff5e0"), max(1.5, r * 0.16)))
        p.setBrush(QColor("#ee9e38"))
        p.drawEllipse(QPointF(cx, cy), r, r)
        p.setFont(font(max(10, round(r * 1.25)), True))
        p.setPen(QColor("#ffffff"))
        p.drawText(QRectF(cx - r, cy - r, 2 * r, 2 * r), Qt.AlignCenter, "!")
    elif pose == 1 and elapsed >= 2.0 and n >= 88:
        tag = format_duration(elapsed)
        tf = font(max(10, round(n * 0.105)), True)
        p.setFont(tf)
        tw = math.ceil(QFontMetricsF(tf).horizontalAdvance(tag)) + 12
        th = max(16, round(n * 0.16))
        rect = QRectF((n - tw) / 2, n - th - 2, tw, th)
        p.setPen(QPen(QColor("#b896ff"), 1.2))
        p.setBrush(QColor("#262134"))
        p.drawRoundedRect(rect, th / 2, th / 2)
        p.setPen(QColor("#ede4ff"))
        p.drawText(rect, Qt.AlignCenter, tag)


class StableSlot:
    """Keep a confirmed gap through transient UI Automation misses."""
    def __init__(self):
        self.current = None
        self.pending = None
        self.misses = 0

    @staticmethod
    def near(a, b):
        return a and b and a[3] == b[3] and all(abs(x - y) <= 3 for x, y in zip(a, b))

    def observe(self, slot):
        if not slot:
            self.misses += 1
            self.pending = None
            if self.misses >= 3:
                self.current = None
            return
        self.misses = 0
        if self.near(self.current, slot):
            self.pending = None
        elif not self.current or self.current[3] != slot[3] or self.near(self.pending, slot):
            self.current = slot
            self.pending = None
        else:
            self.pending = slot

    def layout(self, W, B, dpi, font_size):
        if not self.current:
            return
        start, gap, offset, outer = self.current
        if not 12 * dpi < offset < B - 12 * dpi:
            return
        if outer != W:
            if abs(W - outer) > outer * .25:
                return
            start += round((W - outer) / 2)
            if start < 0 or start + gap > W:
                return
        room = gap - round(24 * dpi)
        if room < 184 * dpi:
            return
        count = 4 if room >= 330 * dpi else 3 if room >= 237 * dpi else 2
        units = {4: 388, 3: 278, 2: 192}[count]
        scale = min(dpi * font_size / 10, room / units, 1.5 * dpi)
        width, height = round(units * scale), round(24 * dpi)
        return start + (gap - width) // 2, B - offset - height // 2, width, height, scale, count


class Hud:
    def __init__(self, panel):
        self.o = panel
        self.host = panel.host
        self.drag = None
        self.poke = 0
        self.slot = StableSlot()
        self.pending_bg = None
        self.bg = (32, 32, 32)
        self.sample_at = 0
        panel.approval.slot.connect(self.set_slot)
        self.tapped = 0.0
        self.flipped = 0.0
        self.landed = 0.0
        self.celebrate_at = 0.0
        self.last_complete = 0.0
        self.last_session = None
        self.facing = facing(panel.cfg)
        self.flip_from = self.facing
        self.dragged = False
        self.drag_tilt = 0.0
        self.last_drag_x = None
        self.tap_times = []
        self.particles = []
        self.animation = QTimer(panel)
        self.animation.setTimerType(Qt.PreciseTimer)
        self.animation.timeout.connect(self.frame)
        self.pet, self.bar, self.bubble = [Layer(self.host, n, self.input) for n in ('pet', 'bar', 'bubble')]
        self.layers = (self.pet, self.bar, self.bubble)
        self.last = None
        self.moving = False
        self.event_hook()

    def event_hook(self):
        import win32process
        tid, pid = win32process.GetWindowThreadProcessId(self.host)
        cbtype = ct.WINFUNCTYPE(None, H, wt.DWORD, H, ct.c_long, ct.c_long, wt.DWORD, wt.DWORD)

        def changed(hook, event, hwnd, obj, child, thread, stamp):
            if hwnd != self.host or obj or child or not w.IsWindow(hwnd):
                return
            size = w.GetClientRect(hwnd)
            if size != self.last and not self.moving:
                self.moving = True
                QTimer.singleShot(0, self.relayout)

        self.cb = cbtype(changed)
        u.SetWinEventHook.argtypes = [wt.DWORD, wt.DWORD, H, cbtype, wt.DWORD, wt.DWORD, wt.DWORD]
        u.SetWinEventHook.restype = H
        self.hook = u.SetWinEventHook(0x800b, 0x800b, None, self.cb, pid, tid, 0)

    def relayout(self):
        self.moving = False
        if w.IsWindow(self.host):
            self.update()
            self.o.approval.wake.set()

    def set_slot(self, start, width, offset, outer):
        valid = start >= 0 and width > 0 and start + width <= outer and offset > 0
        old = self.slot.current
        self.slot.observe((start, width, offset, outer) if valid else None)
        if self.slot.current != old:
            self.update()

    def spawn_particles(self, kind, count=4):
        if not self.o.cfg.get("animate", True):
            return
        now = time.perf_counter()
        palette_map = {
            "heart": ("#ff8ab4", "#ff6fa5", "#c5a3ff"),
            "sparkle": ("#c5a3ff", "#7ee6c4", "#ffe08a"),
        }
        colors = palette_map.get(kind, ("#c5a3ff", "#7ee6c4"))
        for _ in range(count):
            self.particles.append((
                kind,
                random.uniform(0.28, 0.72),
                random.uniform(0.18, 0.42),
                random.uniform(-0.22, 0.22),
                random.uniform(-0.34, -0.16),
                now,
                random.uniform(0.75, 1.15),
                random.choice(colors),
            ))
        self.particles = self.particles[-16:]

    def flip_scale(self):
        t = min(1., (time.perf_counter() - self.flipped) / .20)
        return self.flip_from + (self.facing - self.flip_from) * (.5 - .5 * math.cos(t * math.pi))

    def face(self, direction):
        if direction == self.facing:
            return
        self.flip_from = self.flip_scale()
        self.facing = direction
        self.flipped = time.perf_counter()
        self.ensure_timer(fast=True)

    def ensure_timer(self, fast=False):
        interval = 33 if fast else 75
        if not self.animation.isActive() or self.animation.interval() != interval:
            self.animation.start(interval)

    def frame(self):
        self.update()

    def close(self):
        if self.hook:
            u.UnhookWinEvent(H(self.hook))
            self.hook = None
        for item in self.layers:
            item.destroy()

    def input(self, name, h, msg, wp, lp):
        if msg == c.WM_LBUTTONDOWN and name == 'pet':
            w.SetCapture(h)
            self.dragged = False
            pos = w.GetCursorPos()
            self.last_drag_x = pos[0]
            self.drag_tilt = 0.0
            self.drag = (pos, self.pet.geom[:2])
        elif msg == c.WM_MOUSEMOVE and self.drag and wp & 1:
            (x, y), (a, b) = self.drag
            i, j = w.GetCursorPos()
            if not self.dragged and abs(i - x) + abs(j - y) <= 5:
                return
            self.dragged = True
            dx = i - (self.last_drag_x if self.last_drag_x is not None else i)
            self.last_drag_x = i
            self.drag_tilt = max(-11.0, min(11.0, self.drag_tilt * 0.55 + dx * 0.45))
            _, _, width, height = w.GetClientRect(self.host)
            n = self.pet.geom[2]
            a, b = max(0, min(width - n, a + i - x)), max(0, min(height - n, b + j - y))
            w.SetWindowPos(h, 0, a, b, 0, 0, 17)
            self.pet.geom = (a, b, n, n)
            self.face(-1 if a + n / 2 < width / 2 else 1)
            self.update()
        elif msg == c.WM_LBUTTONUP:
            if self.drag:
                (x, y), _ = self.drag
                self.drag = None
                self.drag_tilt = 0.0
                self.last_drag_x = None
                w.ReleaseCapture()
                i, j = w.GetCursorPos()
                if self.dragged or abs(i - x) + abs(j - y) > 5:
                    _, _, width, height = w.GetClientRect(self.host)
                    dpi = u.GetDpiForWindow(self.host) / 96 or 1
                    self.o.cfg.update(dock_after_drag(width, height, self.pet.geom, dpi))
                    self.face(facing(self.o.cfg))
                    self.landed = time.perf_counter()
                    self.o.save()
                    self.update()
                    return
            if name == 'bar':
                QTimer.singleShot(0, lambda: self.o.open(1))
            elif name == 'bubble':
                QTimer.singleShot(0, self.o.dismiss_bubble)
            else:
                now = time.perf_counter()
                self.poke = time.time() + .32
                self.tapped = now
                self.tap_times = [t for t in self.tap_times if now - t < 2.0] + [now]
                combo = len(self.tap_times)
                if combo >= 3:
                    self.spawn_particles("heart", 5)
                else:
                    self.spawn_particles("sparkle", 3)
                self.ensure_timer(fast=True)
                self.update()
                QTimer.singleShot(0, lambda c_count=combo: self.o.cycle(c_count))
        elif msg == c.WM_CAPTURECHANGED:
            if self.drag:
                self.drag = None
                self.drag_tilt = 0.0
                self.last_drag_x = None
                self.update()
        elif msg == c.WM_RBUTTONUP:
            if name == 'pet':
                QTimer.singleShot(0, self.o.toggle_details)
            elif name == 'bar' and hasattr(self.o, "bar_menu"):
                QTimer.singleShot(0, self.o.bar_menu)
            else:
                QTimer.singleShot(0, lambda: self.o.open(0))

    def update(self):
        import observer as ui
        o = self.o
        if not w.IsWindow(self.host) or w.IsIconic(self.host):
            if self.animation.isActive():
                self.animation.stop()
            return
        self.last = w.GetClientRect(self.host)
        _, _, W, B = self.last
        dpi = u.GetDpiForWindow(self.host) / 96 or 1
        if W < 300 or B < 220:
            for l in self.layers:
                l.hide()
            if self.animation.isActive():
                self.animation.stop()
            return
        now = time.time()
        perf = time.perf_counter()
        s = o.s
        animated = bool(o.cfg.get("animate", True))

        if o.following != self.last_session:
            self.last_session = o.following
            self.last_complete = s.complete
        elif s.complete and s.complete != self.last_complete:
            if self.last_complete and 0 <= now - s.complete < 12:
                self.celebrate_at = perf
                self.spawn_particles("sparkle", 6)
            self.last_complete = s.complete

        self.particles = [pt for pt in self.particles if perf - pt[5] < pt[6]]

        n = min(W, B, round(o.cfg["size"] * dpi))
        pose = 4 if now < self.poke else 2 if o.waiting() else 1 if s.status == "思考中" else 3 if 0 < now - s.complete < 10 else 0
        pm = o.photo if not o.photo.isNull() else o.frames[pose]
        flip = round(self.flip_scale(), 3)
        cpos = cursor_pos()
        hover = self.pet.visible and not self.drag and window_at(cpos) == self.pet.h
        side = o.cfg.get("side", "right")
        sx, sy, dy_frac, angle = pet_motion(
            pose, perf, self.tapped, self.landed, self.celebrate_at, hover, self.drag_tilt, animated, side,
        )
        elapsed = s.elapsed(now) if pose == 1 else 0.0
        elapsed_sec = int(elapsed) if elapsed >= 2 else 0
        fx_tick = round(perf * 14) if (self.particles or (animated and pose in (1, 2))) else 0

        if self.drag:
            anchor_x, anchor_y = n * .5, n * .65
        else:
            anchor_x = 0.0 if side == "left" else float(n) if side == "right" else n * .5
            anchor_y = float(n)

        def sprite(p):
            p.save()
            p.translate(anchor_x, anchor_y + dy_frac * n)
            p.rotate(angle)
            p.scale(sx, sy)
            p.translate(-anchor_x, -anchor_y)
            p.translate(n * .5, 0)
            p.scale(math.copysign(max(.045, abs(flip)), flip), 1.0)
            p.translate(-n * .5, 0)
            p.drawPixmap(0, 0, n, n, pm)
            p.restore()
            draw_pet_fx(p, n, pose, perf, self.particles, elapsed, animated)

        px, py = self.pet.geom[:2] if self.drag else dock_position(W, B, n, o.cfg)
        self.pet.place(px, py, n, n, (pm.cacheKey(), flip, sx, sy, dy_frac, angle, side, pose, elapsed_sec, fx_tick), sprite)

        fast_needed = (
            bool(self.particles)
            or perf < max(self.tapped + .36, self.flipped + .22, self.landed + .30, self.celebrate_at + 2.3)
            or (animated and pose in (1, 2))
        )
        if fast_needed:
            self.ensure_timer(fast=True)
        elif animated:
            self.ensure_timer(fast=False)
        elif self.animation.isActive():
            self.animation.stop()

        for layer in reversed(self.layers):
            if layer.visible:
                if w.GetTopWindow(self.host) not in [l.h for l in self.layers]:
                    for q in self.layers:
                        if q.visible:
                            w.SetWindowPos(q.h, 0, 0, 0, 0, 0, 19)
                break

        a, b = o.rates()
        layout = self.slot.layout(W, B, dpi, o.cfg['font'])
        if o.cfg["bar"] and layout:
            x, ybar, width, height, scale, count = layout
            ctx = s.ctx / s.capacity if s.capacity else 0
            low_a = bool(a and a[0] < 25 and (not a[1] or a[1] > now))
            low_b = bool(b and b[0] < 25 and (not b[1] or b[1] > now))
            items = (
                ('上下文', ui.context(s), ctx, False),
                ('Token', ui.compact(s.total), None, False),
                ('5h', ui.left(a), None, low_a),
                ('每周', ui.left(b), None, low_b),
            )
            if count < 4:
                items = (items[0],) + items[2:count + 1]
            if now >= self.sample_at:
                self.sample_at = now + 1
                pos = w.ClientToScreen(self.host, (max(0, x - 4), ybar + height // 2))
                if w.GetAncestor(w.WindowFromPoint(pos), 2) == self.host:
                    rgb = sample_color(pos)
                    if rgb is not None:
                        pixel = tuple((rgb >> shift) & 255 for shift in (0, 8, 16))
                        if 0 <= rgb <= 0xffffff and max(pixel) - min(pixel) < 20 and pixel != (25, 24, 25):
                            if pixel == self.pending_bg or not self.bar.visible:
                                self.bg = pixel
                            self.pending_bg = pixel
            bar_hover = window_at(cpos) == self.bar.h
            active = s.status == "思考中"
            pulse = round((perf * 0.45) % 1.0, 2) if (active and animated) else 0.0
            self.bar.place(
                x, ybar, width, height, (items, self.bg, bar_hover, active, pulse),
                lambda p: draw_strip(p, width, height, scale, items, self.bg, bar_hover, active, pulse),
            )
        else:
            self.bar.hide()

        if o.until > 0 and self.bubble.visible and window_at(cpos) == self.bubble.h:
            o.until = max(o.until, now + 1)
        if now >= o.until:
            self.bubble.hide()
            o.stage = 0
        else:
            txt = o.caption
            dark = QColor(*self.bg).lightness() < 136
            bg, edge, fg, _, _, green, amber, _, lavender, coral = palette(dark)
            if o.stage == 1 and txt.startswith("5h  "):
                rows = usage_rows(s, a, b)
                total = ui.compact(s.total)
                meta = o.usage_meta() if hasattr(o, "usage_meta") else {}
                bx, by, width, height, scale = bubble_rect(W, B, self.pet.geom, dpi)
                self.bubble.place(
                    bx, by, width, height, (rows, total, dark, tuple(sorted(meta.items()))),
                    lambda p: draw_usage(p, scale, rows, total, dark, meta),
                )
                return
            txt, body_w, body_h, flags = speech_bubble_metrics(txt)
            mood = getattr(o, "mood", "chat")
            accent = {
                "alert": amber,
                "warn": coral,
                "done": green,
                "love": "#ff8ab4",
                "chat": lavender,
            }.get(mood, lavender)
            bx, by, width, height, scale, tail_dir, tail_pos = speech_bubble_rect(
                W, B, self.pet.geom, dpi, body_w, body_h,
            )

            def text(p):
                draw_speech_bubble(
                    p, body_w, body_h, scale, tail_dir, tail_pos,
                    bg, edge, fg, accent, mood, txt, flags,
                )

            self.bubble.place(
                bx, by, width, height,
                (txt, dark, accent, mood, tail_dir, round(tail_pos, 1)), text,
            )
