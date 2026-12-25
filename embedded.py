"""Manual, owner-bound Codex tools for Windows. No global topmost windows."""
import os, sys, time, subprocess
from pathlib import Path
import win32gui as win
from PySide6.QtWidgets import QApplication, QLabel
from PySide6.QtGui import QWindow
from PySide6.QtCore import QLockFile, Qt, QTimer, QRect, QEvent
import observer as ui
from child_hud import Hud, dock_position
from toolbar_tracker import Tracker

root = Path(os.environ["LOCALAPPDATA"])/"CodexObserver"
root.mkdir(exist_ok=True)
log = root/"embedded.log"
def note(s):
    with log.open('a',encoding='utf8') as fp:
        fp.write(time.strftime('%H:%M:%S ')+str(s)+'\n')

def exception(kind,msg,tb):
    import traceback
    note(''.join(traceback.format_exception(kind,msg,tb)))
    if QApplication.instance(): QApplication.quit()
sys.excepthook=exception

class Embedded(ui.Panel):
    def __init__(self,hwnd):
        self.host=hwnd
        self.mounted=False
        self.native=QWindow.fromWinId(hwnd)
        if self.native is None: raise RuntimeError("Codex window unavailable")
        super().__init__(root/"embedded.json")
        self.drag_start=None
        self.title_area.setCursor(Qt.OpenHandCursor)
        self.title_area.setToolTip("拖动标题栏移动观察窗，双击恢复自动贴边")
        for child in self.title_area.findChildren(QLabel):
            child.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.title_area.installEventFilter(self)
        self.tray.setToolTip("Codex Observer · 窗口内挂件")
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Tool)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setWindowTitle("Codex Observer - details")
        handle=int(self.winId())
        self.windowHandle().setTransientParent(self.native)
        note(f"details {handle} host={hwnd}")
        self.approval=Tracker()
        self.approval.changed.connect(self.checked)
        self.approval.title.connect(self.follow_title)
        self.hud=Hud(self)
        QApplication.instance().aboutToQuit.connect(self.hud.close)
        self.mounted=True
        self.check_buttons()
        self.tracker_timer=QTimer(self)
        self.tracker_timer.timeout.connect(self.check_buttons)
        self.tracker_timer.start(6500)
        self.watch=QTimer(self)
        self.watch.timeout.connect(self.position)
        self.watch.start(100)
        self.position()
        self.say("龙娘就位！✦ 左键看额度 · 右键开详情",5,stage=0,mood="chat")
    def check_buttons(self):
        if self.mounted and not self.approval.isRunning() and win.IsWindow(self.host) and not win.IsIconic(self.host):
            self.approval.handle=self.host
            self.approval.start()
    def area(self):
        if not win.IsWindow(self.host):return QRect()
        _,_,w,h=win.GetClientRect(self.host)
        x,y=win.ClientToScreen(self.host,(0,0))
        screen=self.native.screen() or QApplication.primaryScreen()
        scale=screen.devicePixelRatio()
        base=screen.geometry()
        a=QRect(base.x()+round((x-base.x())/scale),base.y()+round((y-base.y())/scale),round(w/scale),round(h/scale))
        return a.intersected(screen.availableGeometry())
    def place(self,obj,x,y,w,h):
        r=self.area()
        x=r.x()+max(0,min(x,r.width()-w))
        y=r.y()+max(0,min(y,r.height()-h))
        if obj.geometry()!=QRect(x,y,w,h):obj.setGeometry(x,y,w,h)
        if not obj.isVisible():obj.show()
    def position(self):
        if not self.mounted:return
        if not win.IsWindow(self.host) or (root/"detach.request").exists():
            QApplication.quit();return
        if win.IsIconic(self.host) or not win.IsWindowVisible(self.host):
            self.hide()
            for layer in self.hud.layers:layer.hide()
            return
        if (root/"show.request").exists():
            (root/"show.request").unlink(missing_ok=True)
            self.open(0)
            self.activateWindow()
        g=self.area()
        w,h=g.width(),g.height()
        if w<300 or h<220:
            self.hide()
            for layer in self.hud.layers:layer.hide()
            return
        self.hud.update()
        if self.isVisible():self.dock()
    def eventFilter(self,obj,event):
        if obj is getattr(self,"title_area",None):
            kind=event.type()
            if kind==QEvent.MouseButtonDblClick and event.button()==Qt.LeftButton:
                self.drag_start=None
                self.title_area.setCursor(Qt.OpenHandCursor)
                self.cfg.pop("details_pos",None)
                self.save()
                self.dock()
                return True
            if kind==QEvent.MouseButtonPress and event.button()==Qt.LeftButton:
                self.drag_start=event.globalPosition().toPoint()-self.pos()
                self.title_area.setCursor(Qt.ClosedHandCursor)
                return True
            if self.drag_start is not None and kind==QEvent.MouseMove:
                point=event.globalPosition().toPoint()-self.drag_start-self.area().topLeft()
                self.place(self,point.x(),point.y(),self.width(),self.height())
                return True
            if self.drag_start is not None and kind==QEvent.MouseButtonRelease:
                self.drag_start=None
                self.title_area.setCursor(Qt.OpenHandCursor)
                pos=self.pos()-self.area().topLeft()
                self.cfg["details_pos"]=[pos.x(),pos.y()]
                self.save()
                return True
        return super().eventFilter(obj,event)
    def hideEvent(self,event):
        self.drag_start=None
        self.title_area.setCursor(Qt.OpenHandCursor)
        super().hideEvent(event)
    def dock(self):
        if self.drag_start is not None and self.isVisible():return
        g=self.area()
        w,h=g.width(),g.height()
        # Leave the pet accessible for the second right click.
        width=min(w,556)
        height=min(772,h-64)
        if "details_pos" in self.cfg:
            x,y=self.cfg["details_pos"]
            self.place(self,x,y,width,height)
            return
        size=min(w,h,self.cfg["size"])
        left,top=dock_position(w,h,size,self.cfg)
        margin=20
        if left+size>w-576 and top<48+height and top+size>48:
            if left>=self.minimumWidth()+8:
                margin=w-left+8
            elif w-left-size>=self.minimumWidth()+8:
                margin=min(20,w-left-size-self.minimumWidth()-8)
            elif self.cfg["side"]=="bottom" and top>=self.minimumSizeHint().height()+16:
                height=min(height,top-16)
                self.place(self,w-margin-556,8,min(w-margin,556),height)
                return
        self.place(self,w-margin-556,48,min(w-margin,556),height)
    def open(self,index):
        self.until=0
        self.hud.bubble.hide()
        self.tabs.setCurrentIndex(index)
        self.dock()
        self.raise_()
        self.activateWindow()
    def keyPressEvent(self,e):
        if e.key()==Qt.Key_Escape:self.hide()
        else:super().keyPressEvent(e)

if __name__=="__main__":
    app=ui.app=QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    app.setStyleSheet(ui.CSS)
    lock=QLockFile(str(root/"embedded.lock"))
    if not lock.tryLock(50):
        (root/"show.request").touch()
        sys.exit()
    (root/"show.request").unlink(missing_ok=True)
    (root/"detach.request").unlink(missing_ok=True)
    if not (root/"embedded.json").exists():
        (root/"embedded.json").write_text('{"size":108,"y":1,"sound":true,"sound_pack":"soft"}',encoding="utf8")
    found=ui.target()
    if not found:
        subprocess.Popen(
            ["explorer.exe", r"shell:AppsFolder\OpenAI.Codex_2p2nqsd0c76g0!App"],
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        for _ in range(100):
            time.sleep(.5)
            found=ui.target()
            if found:break
    if not found:
        note("No visible Codex window")
        sys.exit(1)
    panel=Embedded(found[0])
    app.exec()
    panel.reader.requestInterruption()
    panel.approval.requestInterruption()
    panel.approval.wake.set()
    panel.reader.wait()
    panel.approval.wait()
    note("detached")
