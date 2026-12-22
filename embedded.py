"""Manual, owner-bound Codex tools for Windows. No global topmost windows."""
import os, sys, time, subprocess
from pathlib import Path
import win32gui as win
import win32con as wc
from PySide6.QtWidgets import QApplication, QPushButton, QCheckBox, QLabel
from PySide6.QtGui import QWindow, QIcon, QPixmap
from PySide6.QtCore import QLockFile, Qt, QTimer, QRect
import observer as ui
from child_hud import Hud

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
        self.cfg["follow"]=True
        skin=root/"skins"/"gpt-q"
        images=[QPixmap(str(skin/(name+".webp"))) for name in ("idle","eat","wait","grin","xd")]
        if all(not p.isNull() for p in images):
            self.pet.frames[0]=images
            self.setWindowIcon(QIcon(images[0]))
            self.tray.setIcon(self.windowIcon())
            self.findChildren(QLabel)[0].setPixmap(images[0].scaled(46,46,Qt.KeepAspectRatio,Qt.SmoothTransformation))
            note("five WebP sprites loaded")
        for box in self.findChildren(QCheckBox):
            if "跟随" in box.text():box.hide()
            if "紫藤" in box.text():box.setText("改用备用紫色小龙")
        for btn in self.findChildren(QPushButton):
            if btn.text()=="退出":btn.setText("退出挂件")
        self.tray.setToolTip("Codex Observer · 窗口内挂件")
        for obj,name in [(self,"details")]:
            obj.setWindowFlags(Qt.FramelessWindowHint | Qt.Tool |
                               (Qt.WindowDoesNotAcceptFocus if obj is not self else Qt.WindowFlags()))
            obj.setAttribute(Qt.WA_ShowWithoutActivating)
            obj.setWindowTitle("Codex Observer - "+name)
            obj.winId()
            obj.windowHandle().setTransientParent(self.native)
            handle=int(obj.winId())
            note(f"{name} {handle} host={hwnd}")
        self.hide()
        self.hud=Hud(self)
        self.approval.composer.connect(self.hud.anchor)
        self.resize_check=QTimer(self)
        self.resize_check.setSingleShot(True)
        self.resize_check.timeout.connect(self.check_buttons)
        self.resize_check.start(100)
        QApplication.instance().aboutToQuit.connect(self.hud.close)
        self.mounted=True
        self.watch=QTimer(self)
        self.watch.timeout.connect(self.position)
        self.watch.start(100)
        self.position()
        self.say("左键查看用量  ·  右键打开观察窗",5)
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
            for widget in (self.pet,self.bar,self.bubble,self):widget.hide()
            return
        if (root/"show.request").exists():
            (root/"show.request").unlink(missing_ok=True)
            self.open(0)
            self.activateWindow()
        g=self.area()
        w,h=g.width(),g.height()
        self.win=(self.host,0,0,w,h)
        if w<300 or h<220:
            for widget in (self.pet,self.bar,self.bubble,self):widget.hide()
            return
        self.hud.update()
        if self.isVisible():self.dock()
    def dock(self):
        g=self.area()
        w,h=g.width(),g.height()
        self.place(self,w-548,48,min(w,528),min(690,h-64))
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
        (root/"embedded.json").write_text('{"size":108,"y":1,"sound":false}',encoding="utf8")
    found=ui.target()
    if not found:
        subprocess.Popen(["explorer.exe",r"shell:AppsFolder\OpenAI.Codex_2p2nqsd0c76g0!App"])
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
    panel.reader.wait()
    panel.approval.wait()
    note("detached")

