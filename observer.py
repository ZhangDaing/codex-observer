"""Shared state and details window for the Windows widget."""
import math, time, random, json, os
from pathlib import Path
from datetime import date, timedelta, datetime
from collections import Counter
from PySide6.QtWidgets import (
    QApplication, QWidget, QLabel, QPushButton, QVBoxLayout, QHBoxLayout,
    QTabWidget, QComboBox, QCheckBox, QSpinBox, QLineEdit, QFileDialog, QSystemTrayIcon, QMenu,
    QTextBrowser, QToolButton, QGridLayout, QScrollArea, QFrame,
)
from PySide6.QtCore import Qt, QTimer, QThread, Signal
from PySide6.QtGui import QIcon, QPixmap, QCursor
import win32gui, win32process, win32api
from usage import Store, Session, desktop_thread, thread_key, streak_days
from pet import load_frames
from inspector import (
    CSS, Overview, Conversation, Selector, ToggleSwitch, label,
    format_context_html, format_daily_html, format_usage_summary,
)
from child_hud import format_duration
from chat import Transcript
import sound as sfx
import updater
from copy import deepcopy

app = None


def _app():
    return QApplication.instance() or app


def compact(n):
    return f"{n/1e6:.2f}M" if n >= 1e6 else f"{n/1000:.1f}K" if n >= 1000 else str(n)


def left(w):
    if not w or (w[1] and w[1] <= time.time()):
        return "—"
    return f"{w[0]:g}%"


def quota(w):
    s = left(w)
    if s == "—" or not w[1]:
        return s
    m = math.ceil((w[1] - time.time()) / 60)
    return f"{s}  ·  {m//60}时{m%60:02}分"


def context(s):
    return f"{100*s.ctx/s.capacity:.1f}%" if s.capacity else "—"


def turn(s):
    diff = []
    for key, name in [(300, "5h"), (10080, "周")]:
        a, b = s.base_rate.get(key), s.rate.get(key)
        if a and b and a[1] == b[1] and a[0] >= b[0]:
            diff.append(f"{name} −{a[0]-b[0]:g}pp")
    extra = f"  ·  {s.turn_tools} 次工具" if s.turn_tools else ""
    return f"本轮 +{compact(s.turn)} Token{extra}" + ("  " + "  ".join(diff) if diff else "")


COMBO_LINES = (
    "呜哇别戳龙角啦！(＞﹏＜)",
    "再摸要炸毛咯~",
    "戳我也不多送额度啦！",
    "摸头加满 buff！✦",
    "嘿嘿，祝一次过测！♥",
)


def smart_line(s, a, b, cfg, today_total=0, streak=0, combo=0, now=None):
    """Choose a charming, context-aware line and mood for the dragon girl."""
    dt = now or datetime.now()
    hit = s.cache_hit
    tokens_map = dict(
        model=s.model,
        tokens=compact(s.total),
        today_tokens=compact(today_total),
        ctx_pct=context(s).rstrip("%"),
        ctx_used=compact(s.ctx),
        ctx_max=compact(s.capacity),
        quota_5h=left(a).rstrip("%"),
        quota_week=left(b).rstrip("%"),
        cache_hit=f"{hit:.1%}" if hit is not None else "—",
        status=s.status,
        tool=s.last_tool or "工具",
        elapsed=format_duration(s.elapsed()),
        streak=str(streak),
    )

    def render_tpl(tpl):
        for k, v in tokens_map.items():
            tpl = tpl.replace("{" + k + "}", v)
        return tpl[:96]

    if combo >= 3:
        return render_tpl(random.choice(COMBO_LINES)), "love"

    pool = []
    if cfg.get("smart_lines", True):
        ratio = s.ctx_ratio
        if ratio is not None and ratio >= 0.85:
            pool.append(("上下文 {ctx_pct}% 啦，快装不下咯~", "warn"))
        if a and a[0] < 20 and (not a[1] or a[1] > time.time()):
            pool.append(("5h 只剩 {quota_5h}% 啦，省着点吃~", "alert"))
        if s.status == "思考中":
            if s.last_tool:
                pool.append(("嚼嚼嚼…正在啃 {tool} ({elapsed})", "chat"))
            else:
                pool.append(("嚼嚼嚼…思考 {elapsed} 啦 ✦", "chat"))
        if hit is not None and hit >= 0.78:
            pool.append(("缓存命中 {cache_hit}，超省 Token！✦", "done"))
        if streak >= 3:
            pool.append(("连续 {streak} 天一起写代码啦！✦", "done"))
        if dt.hour >= 23 or dt.hour < 5:
            pool.append(("这么晚啦，注意休息喔~", "chat"))
        elif 6 <= dt.hour <= 9:
            pool.append(("早安！今日已用 {today_tokens} ✦", "chat"))
        if today_total > 0:
            pool.append(("今日已啃 {today_tokens} Token~", "chat"))

    custom = [(line.strip(), "chat") for line in cfg.get("say", "").split("|") if line.strip()]
    if pool and custom:
        candidates = pool if random.random() < 0.65 else custom
    else:
        candidates = pool or custom or [("龙娘盯梢中！✦", "chat")]
    tpl, mood = random.choice(candidates)
    return render_tpl(tpl), mood


def target():
    wins = []

    def check(h, _):
        if not win32gui.IsWindowVisible(h) or win32gui.IsIconic(h):
            return
        if not win32gui.GetClassName(h).startswith("Chrome_WidgetWin"):
            return
        try:
            proc = win32api.OpenProcess(0x1010, False, win32process.GetWindowThreadProcessId(h)[1])
            path = win32process.GetModuleFileNameEx(proc, 0).lower()
            if "openai.codex_" not in path and not path.endswith("\\codex.exe"):
                return
            l, t, r, b = win32gui.GetWindowRect(h)
            if r - l > 400 and b - t > 300:
                wins.append((h, l, t, r, b))
        except Exception:
            pass

    win32gui.EnumWindows(check, None)
    return wins[0] if wins else None


class Reader(QThread):
    ready = Signal(object)
    messages = Signal(object, object)
    selection = None

    def run(self):
        transcript = Transcript()
        active = None
        db = Store()
        last = None
        route = None
        next_read = 0
        while not self.isInterruptionRequested():
            try:
                current = desktop_thread()
                if current is None:
                    current = route
                if current != route or time.monotonic() >= next_read:
                    refresh = bool(current and current not in db.data)
                    data = {k: s for k, s in db.read(refresh).items() if s.model != "codex-auto-review"}
                    stamp = (current, db.titles, [(k, v.stamp) for k, v in data.items()])
                    if last != stamp:
                        self.ready.emit((deepcopy(data), db.titles, current))
                        last = stamp
                    route = current
                    next_read = time.monotonic() + 1.4
            except Exception:
                self.ready.emit(None)
            selection = self.selection
            if selection != active:
                transcript = Transcript()
                active = selection
            if active:
                try:
                    messages = transcript.read(active[0])
                    if messages is not None:
                        self.messages.emit(active, messages)
                except OSError:
                    self.messages.emit(active, ())
                    transcript = Transcript()
            for _ in range(4):
                if self.isInterruptionRequested() or self.selection != active:
                    break
                self.msleep(100)


class UpdateWorker(QThread):
    checked = Signal(object, str)
    applied = Signal(bool, str, bool)

    def __init__(self, mode="check", info=None):
        super().__init__()
        self.mode = mode
        self.info = info

    def run(self):
        if self.mode == "check":
            try:
                info = updater.check_update()
                self.checked.emit(info, "")
            except Exception as exc:
                self.checked.emit(None, str(exc))
        else:
            ok, msg, should_restart = updater.apply_update(self.info)
            self.applied.emit(ok, msg, should_restart)


class Panel(QWidget):
    custom_skins = True

    def __init__(self, conf):
        super().__init__()
        self.conf = conf
        self.cfg = dict(
            size=118, font=10, side="right", x=.5, y=.82,
            sound=True, sound_pack="soft", report=True, bar=True, animate=True,
            ctx_warn=True, smart_lines=True, auto_update=False, last_update_check=0,
            photo="",
            say="今日已用 {today_tokens} Token~|缓存命中 {cache_hit}，真省！|上下文 {ctx_pct}%，还够用吗？",
        )
        try:
            saved = json.loads(conf.read_text("utf8"))
            self.cfg.update({k: v for k, v in saved.items() if k in self.cfg or k == "details_pos"})
        except Exception:
            pass
        self.photo = QPixmap(self.cfg["photo"]) if self.cfg["photo"] else QPixmap()
        self.s = Session()
        self.data = {}
        self.titles = {}
        self.count = Counter()
        self.route = self.following = None
        self.window_title = ""
        self.until = 0
        self.stage = 0
        self.caption = ""
        self.mood = "chat"
        self.last_seen = {}
        self.warned_ctx = set()
        self.alert = False
        self.frames = load_frames(custom=self.custom_skins)
        self.avatar_pose = -1
        self.setWindowTitle("Codex Observer   /   观察窗")
        self.setWindowIcon(QIcon(self.frames[0]))
        self.setObjectName("panel")
        self.resize(556, 772)
        self.setMinimumWidth(486)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 14)
        layout.setSpacing(10)

        head = QHBoxLayout()
        head.setSpacing(10)
        self.title_area = QWidget()
        title = QHBoxLayout(self.title_area)
        title.setContentsMargins(0, 0, 0, 0)
        title.setSpacing(10)
        self.logo = QLabel()
        self.logo.setObjectName("avatarFrame")
        self.logo.setFixedSize(50, 50)
        self.logo.setAlignment(Qt.AlignCenter)
        self._set_avatar(0)
        title.addWidget(self.logo)

        title_col = QVBoxLayout()
        title_col.setContentsMargins(0, 0, 0, 0)
        title_col.setSpacing(3)
        title_top = QHBoxLayout()
        title_top.setContentsMargins(0, 0, 0, 0)
        title_top.setSpacing(7)
        title_top.addWidget(label("Codex Observer", "title"))
        title_top.addWidget(label("观察窗", "badge"))
        title_top.addStretch()
        title_col.addLayout(title_top)
        self.note = label("正在读取本机会话…", "muted")
        title_col.addWidget(self.note)
        title.addLayout(title_col, 1)
        head.addWidget(self.title_area, 1)

        quit_fn = _app().quit if _app() else self.close
        for name, style_name, fn in (("收起", "ghost", self.hide), ("退出", "danger", quit_fn)):
            b = QPushButton(name)
            b.setObjectName(style_name)
            b.clicked.connect(fn)
            head.addWidget(b, 0, Qt.AlignVCenter)
        layout.addLayout(head)

        self.choose = Selector()
        self.choose.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.choose.setMinimumWidth(200)
        self.choose.currentIndexChanged.connect(self.select)
        layout.addWidget(self.choose)
        self.tabs = QTabWidget()
        self.tabs.tabBar().setExpanding(True)
        layout.addWidget(self.tabs, 1)
        self.chat = Conversation()
        self.over = Overview(lambda: self.tabs.setCurrentWidget(self.chat), self.copy_summary)
        self.detail, self.daily = QTextBrowser(), QTextBrowser()
        scroll = QScrollArea()
        scroll.setFrameShape(QScrollArea.NoFrame)
        scroll.setWidgetResizable(True)
        scroll.setWidget(self.over)
        self.tabs.addTab(scroll, "✦ 概览")
        self.tabs.addTab(self.detail, "◎ 上下文")
        self.detail.document().setDocumentMargin(16)
        self.daily.document().setDocumentMargin(16)

        daily_page = QWidget()
        v = QVBoxLayout(daily_page)
        v.setContentsMargins(0, 8, 0, 0)
        v.setSpacing(10)
        kpi_row = QHBoxLayout()
        kpi_row.setSpacing(8)
        self.kpis = {}
        kpi_specs = (
            ("today", "今日用量", "#7ee6c4"),
            ("week", "近 7 天", "#c7a8ff"),
            ("total", "历史总计", "#8ec0ff"),
            ("streak", "连续活跃", "#f5c469"),
        )
        for k, cap, accent in kpi_specs:
            box = QFrame()
            box.setObjectName("kpiCard")
            bv = QVBoxLayout(box)
            bv.setContentsMargins(11, 9, 11, 9)
            bv.setSpacing(3)
            bv.addWidget(label(cap, "muted"))
            val = label("—", "kpi")
            val.setStyleSheet(f"color:{accent};font-size:16px;font-weight:700")
            bv.addWidget(val)
            kpi_row.addWidget(box, 1)
            self.kpis[k] = val
        v.addLayout(kpi_row)

        heat_card = QFrame()
        heat_card.setObjectName("card")
        hv = QVBoxLayout(heat_card)
        hv.setContentsMargins(14, 12, 14, 12)
        hv.setSpacing(8)
        heat_head = QHBoxLayout()
        heat_head.addWidget(label("近 18 周活跃热力图", "sectionTitle"))
        heat_head.addStretch()
        heat_head.addWidget(label("少", "muted"))
        for swatch_color in ("#312e42", "#285748", "#338266", "#4aa886", "#83dfbb"):
            sw = QLabel()
            sw.setFixedSize(10, 10)
            sw.setStyleSheet(f"background:{swatch_color};border-radius:3px")
            heat_head.addWidget(sw)
        heat_head.addWidget(label("多", "muted"))
        hv.addLayout(heat_head)
        grid = QGridLayout()
        grid.setSpacing(3)
        self.cells = {}
        self.cell_colors = {}
        for i in range(126):
            day = date.today() - timedelta(days=125 - i)
            b = QToolButton()
            b.setFixedSize(17, 17)
            b.clicked.connect(lambda checked=False, d=day: self.days(d))
            grid.addWidget(b, i % 7, i // 7)
            self.cells[day] = b
        hv.addLayout(grid)
        v.addWidget(heat_card)

        span_row = QHBoxLayout()
        span_row.addWidget(label("趋势范围", "muted"))
        self.span = Selector()
        self.span.addItems(["近 7 天", "近 14 天", "近 30 天"])
        self.span.currentIndexChanged.connect(lambda: self.days(getattr(self, "selected", date.today())))
        span_row.addWidget(self.span, 1)
        v.addLayout(span_row)
        v.addWidget(self.daily, 1)
        self.tabs.addTab(daily_page, "▦ 每日")
        self.tabs.addTab(self.chat, "▤ 聊天")

        settings_inner = QWidget()
        sv = QVBoxLayout(settings_inner)
        sv.setContentsMargins(0, 8, 4, 8)
        sv.setSpacing(10)

        def settings_group(title_text):
            frame = QFrame()
            frame.setObjectName("card")
            sv.addWidget(frame)
            gl = QVBoxLayout(frame)
            gl.setContentsMargins(15, 13, 15, 13)
            gl.setSpacing(8)
            gl.addWidget(label(title_text, "sectionTitle"))
            return gl

        g_ui = settings_group("✦ 外观与动态")
        for k, name in (("bar", "显示底部统计条"), ("animate", "桌宠呼吸动画与粒子特效")):
            g_ui.addWidget(ToggleSwitch(name, self.cfg[k], lambda val, key=k: self.setopt(key, val)))
        spin_row = QHBoxLayout()
        spin_row.setSpacing(8)
        for k, name, lo, hi in (("size", "桌宠大小  ", 64, 240), ("font", "统计条字号  ", 8, 16)):
            b = QSpinBox()
            b.setRange(lo, hi)
            b.setPrefix(name)
            b.setValue(self.cfg[k])
            b.valueChanged.connect(lambda val, key=k: self.setopt(key, val))
            spin_row.addWidget(b, 1)
        g_ui.addLayout(spin_row)

        g_msg = settings_group("◈ 提醒与台词")
        for k, name in (
            ("report", "完成时播报本轮用量"),
            ("ctx_warn", "高上下文（≥80%）自动气泡提醒"),
            ("smart_lines", "情境智能台词（结合状态、缓存与时段）"),
            ("sound", "互动与确认提示音"),
        ):
            g_msg.addWidget(ToggleSwitch(name, self.cfg[k], lambda val, key=k: self.setopt(key, val)))
        sound_row = QHBoxLayout()
        sound_row.setSpacing(8)
        sound_row.addWidget(label("提示音色", "muted"))
        self.sound_pick = Selector()
        for key, title in sfx.PACKS:
            self.sound_pick.addItem(title, key)
        idx = max(0, self.sound_pick.findData(self.cfg.get("sound_pack", "soft")))
        self.sound_pick.setCurrentIndex(idx)
        self.sound_pick.currentIndexChanged.connect(
            lambda: self.setopt("sound_pack", self.sound_pick.currentData() or "soft")
        )
        sound_row.addWidget(self.sound_pick, 1)
        b_test = QPushButton("试听 ♫")
        b_test.setObjectName("ghost")
        b_test.clicked.connect(lambda: sfx.play("combo", self.cfg.get("sound_pack", "soft")))
        sound_row.addWidget(b_test)
        g_msg.addLayout(sound_row)
        g_msg.addWidget(label(
            "自定义台词  ·  用 | 分隔，回车保存\n"
            "{model}  {tokens}  {today_tokens}  {ctx_pct}  {ctx_used}  {ctx_max}\n"
            "{quota_5h}  {quota_week}  {cache_hit}  {tool}  {elapsed}  {streak}",
            "muted",
        ))
        edit = QLineEdit(self.cfg["say"])
        edit.setCursorPosition(0)
        edit.editingFinished.connect(lambda: self.setopt("say", edit.text()))
        g_msg.addWidget(edit)

        g_skin = settings_group("♡ 个性皮肤")
        skin_row = QHBoxLayout()
        skin_row.setSpacing(8)
        b_photo = QPushButton("选本机图片替换桌宠 / 取消恢复默认")
        b_photo.clicked.connect(self.photo_pick)
        b_dir = QPushButton("打开皮肤目录")
        b_dir.setToolTip("打开 %LOCALAPPDATA%\\CodexObserver\\skins\\gpt-q 放入自定义五表情")
        b_dir.clicked.connect(self.open_skin_dir)
        skin_row.addWidget(b_photo, 1)
        skin_row.addWidget(b_dir)
        g_skin.addLayout(skin_row)

        g_upd = settings_group("↻ 版本与更新")
        g_upd.addWidget(ToggleSwitch(
            "启动时自动检查上游更新",
            self.cfg.get("auto_update", False),
            lambda val: self.setopt("auto_update", val),
        ))
        cur_sha = updater.local_commit()
        cur_label = f"v{updater.VERSION}" + (f" · {cur_sha[:7]}" if cur_sha else "")
        self.update_status = label(f"当前版本：{cur_label}", "muted")
        self.update_status.setWordWrap(True)
        g_upd.addWidget(self.update_status)
        upd_row = QHBoxLayout()
        upd_row.setSpacing(8)
        self.btn_check_update = QPushButton("检查更新")
        self.btn_check_update.setObjectName("ghost")
        self.btn_check_update.clicked.connect(lambda: self.check_for_updates(manual=True))
        self.btn_apply_update = QPushButton("立即更新")
        self.btn_apply_update.setObjectName("ghost")
        self.btn_apply_update.setVisible(False)
        self.btn_apply_update.clicked.connect(self.install_update)
        upd_row.addWidget(self.btn_check_update, 1)
        upd_row.addWidget(self.btn_apply_update, 1)
        self.btn_restart = QPushButton("重启挂件")
        self.btn_restart.setObjectName("ghost")
        self.btn_restart.clicked.connect(self.restart_app)
        upd_row.addWidget(self.btn_restart, 1)
        g_upd.addLayout(upd_row)

        sv.addStretch()
        settings_scroll = QScrollArea()
        settings_scroll.setFrameShape(QScrollArea.NoFrame)
        settings_scroll.setWidgetResizable(True)
        settings_scroll.setWidget(settings_inner)
        self.tabs.addTab(settings_scroll, "⚙ 设置")

        self.tray = QSystemTrayIcon(self.windowIcon(), self)
        self.tray.setToolTip("Codex Observer")
        menu = QMenu(self)
        menu.addAction("打开观察窗", lambda: self.open(0))
        menu.addAction("复制用量摘要", self.copy_summary)
        menu.addAction("检查更新", lambda: self.check_for_updates(manual=True))
        menu.addAction("重启挂件", self.restart_app)
        menu.addAction("设置", lambda: self.open(self.tabs.count() - 1))
        menu.addSeparator()
        menu.addAction("退出", quit_fn)
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(lambda why: self.open(0) if why == QSystemTrayIcon.Trigger else None)
        self.tray.show()
        self.reader = Reader()
        self.reader.ready.connect(self.receive)
        self.reader.messages.connect(self.receive_messages)
        self.reader.start()
        self.render_timer = QTimer(self)
        self.render_timer.timeout.connect(self.render)
        self.render_timer.start(3000)
        self.update_worker = None
        self.pending_update = None
        if updater.should_auto_check(self.cfg):
            QTimer.singleShot(4000, lambda: self.check_for_updates(manual=False))
        self.render()

    def check_for_updates(self, manual=False):
        if self.update_worker and self.update_worker.isRunning():
            return
        if manual:
            self.btn_check_update.setEnabled(False)
            self.update_status.setText("正在检查上游 GitHub 版本…")
        worker = UpdateWorker("check")
        worker.checked.connect(lambda info, err: self._on_update_checked(info, err, manual))
        self.update_worker = worker
        worker.start()

    def _on_update_checked(self, info, err, manual):
        self.btn_check_update.setEnabled(True)
        self.cfg["last_update_check"] = time.time()
        self.save()
        if err or info is None:
            if manual:
                self.update_status.setText(f"检查失败：{err or '无法连接 GitHub'}")
            return
        self.pending_update = info if info.has_update else None
        self.btn_apply_update.setVisible(info.has_update)
        if info.has_update:
            hint = f"发现新版本 {info.latest}" + (f"：{info.title[:28]}" if info.title else "")
            self.update_status.setText(f"当前 {info.current} → {hint}")
            self.say(f"发现新版本 {info.latest} ✦\n点右键「设置」可更新", 8, 2, mood="done")
            self.play_sound("done")
        elif manual:
            self.update_status.setText(f"已是最新版本（{info.latest}）")

    def install_update(self):
        if not self.pending_update or (self.update_worker and self.update_worker.isRunning()):
            return
        self.btn_check_update.setEnabled(False)
        self.btn_apply_update.setEnabled(False)
        self.update_status.setText("正在下载并应用更新…")
        worker = UpdateWorker("apply", self.pending_update)
        worker.applied.connect(self._on_update_applied)
        self.update_worker = worker
        worker.start()

    def restart_app(self):
        updater.restart_self()
        if _app():
            QTimer.singleShot(150, _app().quit)

    def _on_update_applied(self, ok, msg, should_restart):
        self.btn_check_update.setEnabled(True)
        self.btn_apply_update.setEnabled(True)
        self.update_status.setText(msg)
        if ok:
            self.btn_apply_update.setVisible(False)
            self.pending_update = None
            if should_restart:
                if not getattr(__import__("sys"), "frozen", False):
                    updater.restart_self()
                if _app():
                    QTimer.singleShot(300, _app().quit)

    def _set_avatar(self, pose):
        if pose == self.avatar_pose:
            return
        self.avatar_pose = pose
        ratio = self.devicePixelRatioF()
        pixels = round(42 * ratio)
        pm = self.photo if not self.photo.isNull() else self.frames[pose]
        avatar = pm.scaled(pixels, pixels, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        avatar.setDevicePixelRatio(ratio)
        self.logo.setPixmap(avatar)

    def checked(self, found):
        if found and not self.alert:
            self.warn()
        if self.alert and not found and (self.mood == "alert" or "确认" in self.caption):
            self.until = 0
        self.alert = found

    def closeEvent(self, e):
        e.ignore()
        self.hide()

    def save(self):
        self.conf.write_text(json.dumps(self.cfg, ensure_ascii=False), "utf8")

    def setopt(self, k, val):
        self.cfg[k] = val
        self.save()
        self.avatar_pose = -1
        self.render()
        self.position()

    def position(self):
        pass

    def open(self, index):
        self.tabs.setCurrentIndex(index)
        self.show()
        self.raise_()
        self.activateWindow()

    def photo_pick(self):
        f = QFileDialog.getOpenFileName(self, "本机图片", "", "Image (*.png *.jpg *.webp)")[0]
        self.photo = QPixmap(f) if f else QPixmap()
        self.setopt("photo", f)

    def open_skin_dir(self):
        base = os.environ.get("LOCALAPPDATA")
        if not base:
            return
        folder = Path(base) / "CodexObserver" / "skins" / "gpt-q"
        try:
            folder.mkdir(parents=True, exist_ok=True)
            os.startfile(str(folder))
        except OSError:
            pass

    def copy_summary(self):
        a, b = self.rates()
        title = (self.titles.get(self.following) or "").split("\n")[0] if self.following else ""
        text = format_usage_summary(
            self.s, a, b, self.today_tokens(), title, compact, left, context,
        )
        if _app():
            _app().clipboard().setText(text)
            self.over.flash_copied()

    def bar_menu(self):
        menu = QMenu(self)
        menu.addAction("概览面板", lambda: self.open(0))
        menu.addAction("上下文分析", lambda: self.open(1))
        menu.addAction("每日统计", lambda: self.open(2))
        menu.addAction("搜索聊天记录", lambda: self.open(3))
        menu.addSeparator()
        menu.addAction("复制用量摘要", self.copy_summary)
        menu.addAction("隐藏底部统计条", lambda: self.setopt("bar", False))
        menu.exec(QCursor.pos())
        menu.deleteLater()

    def today_tokens(self):
        return self.count.get(date.today(), 0)

    def current_streak(self):
        return streak_days(self.count)

    def usage_meta(self):
        s = self.s
        status = "等待确认" if self.waiting() else s.status
        if status == "思考中":
            el = s.elapsed()
            status_note = f"✦ 思考中 · {format_duration(el)}" if el >= 1 else "✦ 思考中"
        elif status == "等待确认":
            status_note = f"! {s.pending_tool}" if s.pending_tool else "! 等待确认"
        elif status == "已完成":
            status_note = "✓ 已完成"
        elif status == "已中止":
            status_note = "× 已中止"
        else:
            status_note = "待机中"

        hit = s.cache_hit
        today_n = self.today_tokens()
        extra = ""
        if status == "思考中" and s.last_tool:
            extra = "⚙ " + s.last_tool[:18]
        elif s.turns:
            extra = f"{s.turns} 轮对话"
        return dict(
            model=s.model,
            status=status,
            status_note=status_note,
            cache=f"缓存 {hit:.1%}" if hit is not None else "",
            today=f"今日总计 {compact(today_n)} T" if today_n else "",
            extra=extra,
        )

    def toggle_details(self):
        if self.isVisible():
            self.hide()
        else:
            self.open(0)

    def say(self, msg, seconds, stage=1, mood="chat"):
        self.stage = stage
        self.mood = mood
        self.until = time.time() + seconds
        self.caption = msg
        self.position()

    def dismiss_bubble(self):
        self.until = 0
        self.stage = 0
        self.position()

    def play_sound(self, kind="tap"):
        if self.cfg.get("sound", True):
            sfx.play(kind, self.cfg.get("sound_pack", "soft"))

    def cycle(self, combo=0):
        self.play_sound("combo" if combo >= 3 else "tap")
        s = self.s
        a, b = self.rates()
        if self.stage != 1:
            self.say(
                f"5h  {quota(a)}    周  {quota(b)}\n上下文 {context(s)}   ·   {compact(s.total)} Token",
                10, 1, mood="chat",
            )
        else:
            line, mood = smart_line(
                s, a, b, self.cfg, self.today_tokens(), self.current_streak(), combo=combo,
            )
            self.say(line, 8, 2, mood=mood)

    def waiting(self):
        return self.s.status == "等待确认" or self.alert

    def rates(self):
        recent = max(self.data.values(), key=lambda s: s.rate_time, default=self.s)
        return recent.rate.get(300), recent.rate.get(10080)

    def showEvent(self, event):
        super().showEvent(event)
        self.sync_chat()

    def hideEvent(self, event):
        self.sync_chat(False)
        super().hideEvent(event)

    def sync_chat(self, visible=True):
        path = getattr(self.s, "path", None) if visible and self.isVisible() else None
        selected = self.reader.selection
        if path == (selected[0] if selected else None):
            return
        self.reader.selection = (path, object()) if path else None
        self.chat.messages = ()
        self.chat.search.clear()
        self.chat.display(True)
        self.over.summarize(())
        if path:
            self.chat.body.setPlainText("正在读取本地对话…")

    def receive_messages(self, selection, messages):
        if selection != self.reader.selection:
            return
        self.chat.messages = messages
        self.chat.display()
        self.over.summarize(messages)

    def receive(self, result):
        if result is None:
            self.note.setText("读取失败，正在重试")
            return
        self.data, self.titles, self.route = result
        if not self.choose.view().isVisible():
            prev = self.choose.currentData()
            self.choose.blockSignals(True)
            self.choose.clear()
            self.choose.addItem("自动  ·  跟随当前会话", None)
            for key in sorted(self.data, key=lambda k: -self.data[k].last):
                name = (self.titles.get(key) or key[:8]).split("\n")[0][:56]
                self.choose.addItem(name + "   ·   " + key[-6:], key)
            if prev:
                self.choose.setCurrentIndex(max(0, self.choose.findData(prev)))
            self.choose.blockSignals(False)
        self.count = Counter()
        for row in self.data.values():
            self.count.update(row.day)
        self.select()
        s = self.s
        for key, row in self.data.items():
            old = self.last_seen.get(key)
            if old and row is s and row.complete > old[0] and time.time() - row.complete < 20 and self.cfg["report"]:
                self.say("完成啦！✦  " + turn(row) + "\n" + self.summary, 10, 2, mood="done")
                self.play_sound("done")
            if row is s and row.status == "等待确认" and (not old or old[1] != row.status):
                self.warn()
            self.last_seen[key] = (row.complete, row.status)
        if self.cfg.get("ctx_warn", True) and self.following and s.ctx_ratio is not None and s.ctx_ratio >= 0.80:
            warn_key = (self.following, s.compact)
            if warn_key not in self.warned_ctx:
                self.warned_ctx.add(warn_key)
                if not self.waiting() and time.time() >= self.until:
                    self.say(f"上下文已达 {context(s)}，快装不下咯~", 7, 2, mood="warn")
        peak = max(self.count.values(), default=1) or 1
        self.cell_colors = {}
        for day, b in self.cells.items():
            n = self.count[day]
            color = ["#312e42", "#285748", "#338266", "#4aa886", "#83dfbb"][0 if not n else min(4, 1 + int(3 * (n / peak) ** .45))]
            self.cell_colors[day] = color
            b.setToolTip(f"{day}   {n:,} Token")
        self._update_kpis()
        self.days(getattr(self, "selected", date.today()))

    def _update_kpis(self):
        today = date.today()
        today_n = self.count.get(today, 0)
        week_n = sum(self.count.get(today - timedelta(days=i), 0) for i in range(7))
        total_n = sum(self.count.values())
        streak = self.current_streak()
        self.kpis["today"].setText(compact(today_n))
        self.kpis["week"].setText(compact(week_n))
        self.kpis["total"].setText(compact(total_n))
        self.kpis["streak"].setText(f"{streak} 天")

    def warn(self):
        hint = f"等你确认喔（{self.s.pending_tool}）" if self.s.pending_tool else "等你确认喔 · 看看窗口~"
        self.say(hint, 5, 2, mood="alert")
        self.play_sound("alert")

    def follow_title(self, title):
        self.window_title = title
        if not self.choose.currentData():
            self.select()

    def select(self):
        manual = self.choose.currentData()
        key = manual or thread_key(self.route, self.window_title, self.titles)
        if self.following and self.following != key and not self.caption.startswith("5h  "):
            self.until = 0
        self.following = key
        self.s = self.data.get(key) or Session()
        if not manual and self.choose.count():
            name = (self.titles.get(key) or (key[-6:] if key else "")).split("\n")[0][:56]
            self.choose.setItemText(0, "自动  ·  " + (name if key in self.data else "等待当前会话"))
        self.render()

    def days(self, day):
        self.selected = day
        for d, b in self.cells.items():
            color = self.cell_colors.get(d, "#312e42")
            border = "1.5px solid #dfd2ff" if d == day else "0"
            b.setStyleSheet(f"background:{color};border:{border};border-radius:4px;padding:0")
        span = [7, 14, 30][self.span.currentIndex()]
        self.daily.setHtml(format_daily_html(
            day, self.count, self.data, self.titles, span, compact, self.current_streak(),
        ))

    def render(self):
        s = self.s
        a, b = self.rates()
        self.summary = f"◉  {context(s)}   ·   {compact(s.total)} T    |    5h  {left(a)}    周  {left(b)}"
        pose = 2 if self.waiting() else 1 if s.status == "思考中" else 3 if 0 < time.time() - s.complete < 10 else 0
        self._set_avatar(pose)
        self.sync_chat()
        self.over.refresh(
            s, a, b, "等待确认" if self.waiting() else s.status,
            compact, turn, self.today_tokens(), self.current_streak(),
        )
        self.note.setText(
            f"{len(self.data)} 个本地会话   ·   会话更新 "
            + (datetime.fromtimestamp(s.last).strftime("%m-%d %H:%M:%S") if s.last else "等待匹配，可手动选择会话")
        )
        pos = self.detail.verticalScrollBar().value()
        self.detail.setHtml(format_context_html(s, compact, context))
        self.detail.verticalScrollBar().setValue(pos)
