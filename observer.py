"""Shared state and details window for the Windows widget."""
import math, time, random, json
from datetime import date,timedelta,datetime
from collections import Counter
from PySide6.QtWidgets import (QApplication,QWidget,QLabel,QPushButton,QVBoxLayout,QHBoxLayout,
 QTabWidget,QComboBox,QCheckBox,QSpinBox,QLineEdit,QFileDialog,QSystemTrayIcon,QMenu,
 QTextBrowser,QToolButton,QGridLayout,QScrollArea)
from PySide6.QtCore import Qt,QTimer,QThread,Signal
from PySide6.QtGui import QIcon,QPixmap
import win32gui,win32process,win32api
from usage import Store,Session,desktop_thread,thread_key
from pet import load_frames
from inspector import CSS, Overview, Conversation, Selector, label
from chat import Transcript
from html import escape
from copy import deepcopy

def compact(n):
    return f"{n/1e6:.2f}M" if n>=1e6 else f"{n/1000:.1f}K" if n>=1000 else str(n)

def left(w):
    if not w or (w[1] and w[1]<=time.time()): return "—"
    return f"{w[0]:g}%"

def quota(w):
    s=left(w)
    if s=="—" or not w[1]: return s
    m=math.ceil((w[1]-time.time())/60)
    return f"{s}  ·  {m//60}时{m%60:02}分"

def context(s):
    return f"{100*s.ctx/s.capacity:.1f}%" if s.capacity else "—"

def turn(s):
    diff=[]
    for key,name in [(300,"5h"),(10080,"周")]:
        a,b=s.base_rate.get(key),s.rate.get(key)
        if a and b and a[1]==b[1] and a[0]>=b[0]: diff.append(f"{name} −{a[0]-b[0]:g}pp")
    return f"本轮 +{compact(s.turn)} Token  "+"  ".join(diff)

def target():
    wins=[]
    def check(h,_):
        if not win32gui.IsWindowVisible(h) or win32gui.IsIconic(h): return
        if not win32gui.GetClassName(h).startswith("Chrome_WidgetWin"): return
        try:
            proc=win32api.OpenProcess(0x1010,False,win32process.GetWindowThreadProcessId(h)[1])
            path=win32process.GetModuleFileNameEx(proc,0).lower()
            if "openai.codex_" not in path and not path.endswith("\\codex.exe"): return
            l,t,r,b=win32gui.GetWindowRect(h)
            if r-l>400 and b-t>300: wins.append((h,l,t,r,b))
        except Exception: pass
    win32gui.EnumWindows(check,None)
    return wins[0] if wins else None

class Reader(QThread):
    ready=Signal(object)
    messages=Signal(object,object)
    selection=None

    def run(self):
        transcript=Transcript()
        active=None
        db=Store()
        last=None
        route=None
        next_read=0
        while not self.isInterruptionRequested():
            try:
                current=desktop_thread()
                if current is None:current=route
                if current!=route or time.monotonic()>=next_read:
                    refresh=bool(current and current not in db.data)
                    data={k:s for k,s in db.read(refresh).items() if s.model!="codex-auto-review"}
                    stamp=(current,db.titles,[(k,v.stamp) for k,v in data.items()])
                    if last!=stamp:
                        self.ready.emit((deepcopy(data),db.titles,current))
                        last=stamp
                    route=current
                    next_read=time.monotonic()+1.4
            except Exception: self.ready.emit(None)
            selection=self.selection
            if selection!=active:
                transcript=Transcript()
                active=selection
            if active:
                try:
                    messages=transcript.read(active[0])
                    if messages is not None:self.messages.emit(active,messages)
                except OSError:
                    self.messages.emit(active,())
                    transcript=Transcript()
            for _ in range(4):
                if self.isInterruptionRequested() or self.selection!=active:break
                self.msleep(100)

class Panel(QWidget):
    custom_skins=True
    def __init__(self,conf):
        super().__init__()
        self.conf=conf
        self.cfg=dict(size=118,font=10,side="right",x=.5,y=.82,sound=True,report=True,
                      bar=True,photo="",say="今天已经用掉 {tokens} Token 啦！|{model} 正在陪你写代码。|上下文还够用吗？已用 {ctx_pct}%")
        try:
            saved=json.loads(conf.read_text("utf8"))
            self.cfg.update({k:v for k,v in saved.items() if k in self.cfg or k=="details_pos"})
        except Exception:pass
        self.photo=QPixmap(self.cfg["photo"]) if self.cfg["photo"] else QPixmap()
        self.s=Session()
        self.data={}
        self.titles={}
        self.route=self.following=None
        self.window_title=""
        self.until=0
        self.stage=0
        self.caption=""
        self.last_seen={}
        self.alert=False
        self.frames=load_frames(custom=self.custom_skins)
        self.setWindowTitle("Codex Observer   /   观察窗")
        self.setWindowIcon(QIcon(self.frames[0]))
        self.setObjectName("panel")
        self.resize(540,740)
        self.setMinimumWidth(470)
        layout=QVBoxLayout(self)
        layout.setContentsMargins(18,16,18,16)
        head=QHBoxLayout()
        self.title_area=QWidget()
        title=QHBoxLayout(self.title_area)
        title.setContentsMargins(0,0,0,0)
        logo=QLabel()
        ratio=self.devicePixelRatioF()
        pixels=round(48*ratio)
        avatar=self.frames[0].scaled(pixels,pixels,Qt.KeepAspectRatio,Qt.SmoothTransformation)
        avatar.setDevicePixelRatio(ratio)
        logo.setPixmap(avatar)
        title.addWidget(logo)
        title.addWidget(label("Codex Observer","title"))
        title.addStretch()
        head.addWidget(self.title_area,1)
        actions=[("收起",self.hide),("退出挂件",app.quit)]
        for name,fn in actions:
            b=QPushButton(name);b.clicked.connect(fn);head.addWidget(b)
        layout.addLayout(head)
        self.choose=Selector()
        self.choose.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.choose.setMinimumWidth(200)
        self.choose.currentIndexChanged.connect(self.select)
        layout.addWidget(self.choose)
        self.tabs=QTabWidget()
        layout.addWidget(self.tabs)
        self.chat=Conversation()
        self.over=Overview(lambda:self.tabs.setCurrentWidget(self.chat))
        self.detail,self.daily=QTextBrowser(),QTextBrowser()
        scroll=QScrollArea()
        scroll.setFrameShape(QScrollArea.NoFrame)
        scroll.setWidgetResizable(True)
        scroll.setWidget(self.over)
        self.tabs.addTab(scroll,"概览")
        self.tabs.addTab(self.detail,"上下文")
        self.detail.document().setDocumentMargin(16)
        self.daily.document().setDocumentMargin(16)
        page=QWidget()
        v=QVBoxLayout(page)
        v.addWidget(QLabel("最近 18 周   /   点击方格查看当日用量"))
        grid=QGridLayout()
        grid.setSpacing(3)
        self.cells={}
        for i in range(126):
            day=date.today()-timedelta(days=125-i)
            b=QToolButton()
            b.setFixedSize(17,17)
            b.clicked.connect(lambda checked=False,d=day:self.days(d))
            grid.addWidget(b,i%7,i//7)
            self.cells[day]=b
        v.addLayout(grid)
        self.span=Selector()
        self.span.addItems(["近 7 天","近 14 天","近 30 天"])
        self.span.currentIndexChanged.connect(lambda:self.days(date.today()))
        v.addWidget(self.span)
        v.addWidget(self.daily)
        self.tabs.addTab(page,"每日统计")
        self.tabs.addTab(self.chat,"聊天")
        page=QWidget()
        v=QVBoxLayout(page)
        for k,name in [("bar","显示底部统计条"),("report","完成时播报本轮用量"),("sound","互动与确认提示音")]:
            b=QCheckBox(name)
            b.setChecked(self.cfg[k])
            b.toggled.connect(lambda val,key=k:self.setopt(key,val))
            v.addWidget(b)
        for k,name,lo,hi in [("size","桌宠大小  ",64,240),("font","统计条字号  ",8,16)]:
            b=QSpinBox()
            b.setRange(lo,hi);b.setPrefix(name);b.setValue(self.cfg[k])
            b.valueChanged.connect(lambda val,key=k:self.setopt(key,val))
            v.addWidget(b)
        b=QPushButton("选本机图片替换桌宠  /  取消恢复默认")
        b.clicked.connect(self.photo_pick);v.addWidget(b)
        v.addWidget(QLabel("随机台词   ·   用 | 分隔，回车保存\n{model}  {tokens}  {ctx_pct}  {ctx_used}  {ctx_max}\n{quota_5h}  {quota_week}"))
        edit=QLineEdit(self.cfg["say"])
        edit.editingFinished.connect(lambda:self.setopt("say",edit.text()))
        v.addWidget(edit);v.addStretch()
        self.tabs.addTab(page,"设置")
        self.note=label("正在读取本机会话…","muted")
        layout.addWidget(self.note)
        self.tray=QSystemTrayIcon(self.windowIcon(),self)
        self.tray.setToolTip("Codex Observer")
        menu=QMenu(self)
        menu.addAction("打开观察窗",lambda:self.open(0))
        menu.addAction("设置",lambda:self.open(self.tabs.count()-1))
        menu.addAction("退出",app.quit)
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(lambda why:self.open(0) if why==QSystemTrayIcon.Trigger else None)
        self.tray.show()
        self.reader=Reader()
        self.reader.ready.connect(self.receive)
        self.reader.messages.connect(self.receive_messages)
        self.reader.start()
        self.render_timer=QTimer(self)
        self.render_timer.timeout.connect(self.render)
        self.render_timer.start(5000)
        self.render()
    def checked(self,found):
        if found and not self.alert:self.warn()
        if self.alert and not found and "需要你确认" in self.caption:self.until=0
        self.alert=found
    def closeEvent(self,e):
        e.ignore();self.hide()
    def save(self):
        self.conf.write_text(json.dumps(self.cfg,ensure_ascii=False),"utf8")
    def setopt(self,k,val):
        self.cfg[k]=val;self.save();self.render();self.position()
    def photo_pick(self):
        f=QFileDialog.getOpenFileName(self,"本机图片","","Image (*.png *.jpg *.webp)")[0]
        self.photo=QPixmap(f) if f else QPixmap()
        self.setopt("photo",f)
    def toggle_details(self):
        if self.isVisible():self.hide()
        else:self.open(0)
    def say(self,msg,seconds,stage=1):
        self.stage=stage;self.until=time.time()+seconds
        self.caption=msg;self.position()
    def cycle(self):
        if self.cfg["sound"]:app.beep()
        s=self.s
        a,b=self.rates()
        if self.stage==0:
            self.say(f"5h  {quota(a)}    周  {quota(b)}\n上下文 {context(s)}   ·   {compact(s.total)} Token",10)
        elif self.stage==1:
            line=random.choice(self.cfg["say"].split("|"))
            for key,value in dict(model=s.model,tokens=compact(s.total),ctx_pct=context(s).rstrip("%"),ctx_used=compact(s.ctx),ctx_max=compact(s.capacity),quota_5h=left(a).rstrip("%"),quota_week=left(b).rstrip("%")).items():
                line=line.replace("{"+key+"}",value)
            self.say(line[:90],8,2)
        else:self.until=0;self.position()
    def waiting(self):return self.s.status=="等待确认" or self.alert
    def rates(self):
        recent=max(self.data.values(),key=lambda s:s.rate_time,default=self.s)
        return recent.rate.get(300),recent.rate.get(10080)
    def showEvent(self,event):
        super().showEvent(event)
        self.sync_chat()
    def hideEvent(self,event):
        self.sync_chat(False)
        super().hideEvent(event)
    def sync_chat(self,visible=True):
        path=getattr(self.s,"path",None) if visible and self.isVisible() else None
        selected=self.reader.selection
        if path==(selected[0] if selected else None):return
        self.reader.selection=(path,object()) if path else None
        self.chat.messages=()
        self.chat.search.clear()
        self.chat.display(True)
        self.over.summarize(())
        if path:self.chat.body.setPlainText("正在读取本地对话…")
    def receive_messages(self,selection,messages):
        if selection!=self.reader.selection:return
        self.chat.messages=messages
        self.chat.display()
        self.over.summarize(messages)
    def receive(self,result):
        if result is None:
            self.note.setText("读取失败，正在重试");return
        self.data,self.titles,self.route=result
        if not self.choose.view().isVisible():
            prev=self.choose.currentData()
            self.choose.blockSignals(True)
            self.choose.clear()
            self.choose.addItem("自动  ·  跟随当前会话",None)
            for key in sorted(self.data,key=lambda k:-self.data[k].last):
                name=(self.titles.get(key) or key[:8]).split("\n")[0][:56]
                self.choose.addItem(name+"   ·   "+key[-6:],key)
            if prev:self.choose.setCurrentIndex(max(0,self.choose.findData(prev)))
            self.choose.blockSignals(False)
        self.select()
        s=self.s
        for key,row in self.data.items():
            old=self.last_seen.get(key)
            if old and row is s and row.complete>old[0] and time.time()-row.complete<20 and self.cfg["report"]:
                self.say(turn(row)+"\n"+self.summary,10)
            if row is s and row.status=="等待确认" and (not old or old[1]!=row.status):self.warn()
            self.last_seen[key]=(row.complete,row.status)
        self.count=Counter()
        for row in self.data.values():self.count.update(row.day)
        peak=max(self.count.values(),default=1) or 1
        for day,b in self.cells.items():
            n=self.count[day]
            color=["#383838","#285748","#338266","#4aa886","#83dfbb"][0 if not n else min(4,1+int(3*(n/peak)**.45))]
            b.setStyleSheet(f"background:{color};border:0;border-radius:4px;padding:0")
            b.setToolTip(f"{day}   {n:,}")
        self.days(getattr(self,"selected",date.today()))
    def warn(self):
        self.say("需要你确认  ·  请查看 Codex 窗口",4)
        if self.cfg["sound"]:app.beep()
    def follow_title(self,title):
        self.window_title=title
        if not self.choose.currentData():self.select()
    def select(self):
        manual=self.choose.currentData()
        key=manual or thread_key(self.route,self.window_title,self.titles)
        if self.following and self.following!=key and not self.caption.startswith("5h  "):
            self.until=0
        self.following=key
        self.s=self.data.get(key) or Session()
        if not manual and self.choose.count():
            name=(self.titles.get(key) or (key[-6:] if key else "")).split("\n")[0][:56]
            self.choose.setItemText(0,"自动  ·  "+(name if key in self.data else "等待当前会话"))
        self.render()
    def days(self,day):
        self.selected=day
        counts=getattr(self,"count",Counter())
        lines=[f"<h3>{day}　{counts[day]:,} Token</h3>"]
        for i in range([7,14,30][self.span.currentIndex()]):
            d=date.today()-timedelta(days=i)
            n=counts[d]
            lines.append(f"{d}　<font color='#83eed7'>{'▰'*round(14*n/max(1,max(counts.values(),default=1)))}</font>　{compact(n)}<br>")
        self.daily.setHtml("".join(lines))
    def render(self):
        s=self.s
        a,b=self.rates()
        self.summary=f"◉  {context(s)}   ·   {compact(s.total)} T    |    5h  {left(a)}    周  {left(b)}"
        self.sync_chat()
        self.over.refresh(s,a,b,"等待确认" if self.waiting() else s.status,compact,turn)
        self.note.setText(f"{len(self.data)} 个本地会话   ·   会话更新 "+(datetime.fromtimestamp(s.last).strftime("%m-%d %H:%M:%S") if s.last else "等待匹配，可手动选择会话"))
        detail=f"<h3>上下文已用　{context(s)}</h3>{compact(s.ctx)} / {compact(s.capacity)} Token　·　压缩 {s.compact} 次"
        detail+="<h3>上次压缩后的可见内容 · 字符估算</h3>"
        for name,counts in [("",s.parts),("工具及技能引用 · 次数",s.tools),("命令或参数提及的文件",s.files)]:
            if name:detail+=f"<h3>{name}</h3>"
            for label,n in counts.most_common(40):
                detail+=f"{escape(str(label))}　<font color='#83eed7'>{n:,}</font><br>"
        detail+="<h3>请求历史　/　上下文　/　累计 Token</h3>"
        for tm,ctx,total in reversed(s.history):
            detail+=f"{tm}　　 {compact(ctx)}　　 {compact(total)}<br>"
        pos=self.detail.verticalScrollBar().value()
        self.detail.setHtml(detail)
        self.detail.verticalScrollBar().setValue(pos)
