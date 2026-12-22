"""Per-pixel Windows child surfaces, attached directly to the Codex client."""
import ctypes as ct
from ctypes import wintypes as wt
import time,math
import win32gui as w, win32con as c, win32api
from PySide6.QtCore import Qt,QRectF,QTimer
from PySide6.QtGui import QImage,QPainter,QColor,QFont,QPen

u=ct.WinDLL('user32',use_last_error=True)
g=ct.WinDLL('gdi32',use_last_error=True)
H=wt.HANDLE
g.SetDIBitsToDevice.argtypes=[H,ct.c_int,ct.c_int,wt.DWORD,wt.DWORD,ct.c_int,ct.c_int,wt.UINT,wt.UINT,H,H,wt.UINT]
u.GetDpiForWindow.argtypes=[H]

def paint_bitmap(dc,img):
    width,height=img.width(),img.height()
    info=(ct.c_int32*10)(40,width,-height,0x200001)
    buf=bytes(img.constBits())
    g.SetDIBitsToDevice(dc,0,0,width,height,0,0,0,height,buf,ct.byref(info),0)

class Layer:
    def __init__(self,host,name,callback):
        self.host=host
        self.name=name
        self.callback=callback
        self.key=self.geom=self.image=None
        self.visible=False
        cls=w.WNDCLASS()
        cls.lpszClassName='ObserverLayer'+name+str(id(self))
        cls.hInstance=win32api.GetModuleHandle(None)
        cls.lpfnWndProc=self.message
        cls.hCursor=w.LoadCursor(0,c.IDC_HAND)
        self.cls=cls
        w.RegisterClass(cls)
        self.h=w.CreateWindowEx(c.WS_EX_LAYERED|c.WS_EX_NOACTIVATE,cls.lpszClassName,
            'Codex Observer - '+name,c.WS_CHILD|c.WS_CLIPSIBLINGS,0,0,1,1,host,0,cls.hInstance,None)
        w.SetLayeredWindowAttributes(self.h,0x191819,255,3)
    def message(self,h,msg,wp,lp):
        if msg==c.WM_ERASEBKGND:return 1
        if msg==c.WM_PAINT:
            dc,ps=w.BeginPaint(h)
            try:
                if self.image is not None:paint_bitmap(dc,self.image)
            finally:w.EndPaint(h,ps)
            return 0
        if msg==c.WM_MOUSEACTIVATE:return c.MA_NOACTIVATE
        if msg in (c.WM_LBUTTONDOWN,c.WM_LBUTTONUP,c.WM_MOUSEMOVE,c.WM_RBUTTONUP):
            self.callback(self.name,h,msg,wp,lp)
            return 0
        return w.DefWindowProc(h,msg,wp,lp)
    def place(self,x,y,width,height,key,draw):
        if not w.IsWindow(self.h):return
        rect=(x,y,width,height)
        dirty=(width,height,key)!=self.key
        if dirty:
            im=QImage(width,height,QImage.Format_ARGB32_Premultiplied)
            im.fill(QColor('#191819'))
            p=QPainter(im)
            p.setRenderHint(QPainter.Antialiasing)
            p.setRenderHint(QPainter.SmoothPixmapTransform)
            try:draw(p)
            finally:p.end()
            self.image=im
            self.key=(width,height,key)
        if not self.visible or self.geom!=rect:
            w.SetWindowPos(self.h,0,*rect,c.SWP_NOACTIVATE|c.SWP_SHOWWINDOW)
            self.geom=rect
            self.visible=True
        if dirty:
            w.InvalidateRect(self.h,None,False)
            w.UpdateWindow(self.h)
    def hide(self):
        if self.visible and w.IsWindow(self.h):w.ShowWindow(self.h,0)
        self.visible=False
    def destroy(self):
        if w.IsWindow(self.h):w.DestroyWindow(self.h)

def font(px,bold=False):
    f=QFont("Microsoft YaHei UI")
    f.setPixelSize(px)
    f.setBold(bold)
    return f

def card(p,width,height,scale,fill,border):
    p.setPen(QPen(QColor(border),1))
    p.setBrush(QColor(fill))
    r=min(height/2,12*scale)
    p.drawRoundedRect(QRectF(.5,.5,width-1,height-1),r,r)

def draw_strip(p,W,H,scale,values):
    card(p,W,H,scale,"#1c1d26","#434450")
    p.scale(scale,scale)
    h=H/scale
    for index,(label,value,color,progress) in enumerate(values):
        x=index*112
        if index:
            p.setPen(QColor("#42434e"))
            p.drawLine(x,4,x,int(h)-4)
        if progress is not None:
            a=QRectF(x+12,h/2-5,10,10)
            p.setPen(QPen(QColor("#414250"),2.5))
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(a)
            p.setPen(QPen(QColor(color),2.5,Qt.SolidLine,Qt.RoundCap))
            p.drawArc(a,90*16,-round(5760*min(1,max(0,progress))))
        p.setFont(font(11))
        p.setPen(QColor("#bec0d0"))
        p.drawText(QRectF(x+(29 if progress is not None else 10),0,38,h),Qt.AlignVCenter,label)
        p.setFont(font(12,True))
        p.setPen(QColor(color))
        p.drawText(QRectF(x+44,0,58,h),Qt.AlignRight|Qt.AlignVCenter,value)

class Hud:
    def __init__(self,panel):
        self.o=panel
        self.host=panel.host
        self.drag=None
        self.poke=0
        self.box=None
        self.tapped=0
        self.animation=QTimer(panel)
        self.animation.setTimerType(Qt.PreciseTimer)
        self.animation.timeout.connect(self.frame)
        self.pet,self.bar,self.bubble=[Layer(self.host,n,self.input) for n in ('pet','bar','bubble')]
        self.layers=(self.pet,self.bar,self.bubble)
        self.last=None
        self.moving=False
        self.event_hook()
    def event_hook(self):
        import win32process
        tid,pid=win32process.GetWindowThreadProcessId(self.host)
        cbtype=ct.WINFUNCTYPE(None,H,wt.DWORD,H,ct.c_long,ct.c_long,wt.DWORD,wt.DWORD)
        def changed(hook,event,hwnd,obj,child,thread,stamp):
            if hwnd!=self.host or obj or child or not w.IsWindow(hwnd):return
            # Pure moves are already atomic with the parent. Only resize needs work.
            size=w.GetClientRect(hwnd)
            if size!=self.last and not self.moving:
                self.moving=True
                QTimer.singleShot(0,self.relayout)
        self.cb=cbtype(changed)
        u.SetWinEventHook.argtypes=[wt.DWORD,wt.DWORD,H,cbtype,wt.DWORD,wt.DWORD,wt.DWORD]
        u.SetWinEventHook.restype=H
        self.hook=u.SetWinEventHook(0x800b,0x800b,None,self.cb,pid,tid,0)
    def relayout(self):
        self.moving=False
        if w.IsWindow(self.host):
            self.update()
            self.o.resize_check.start(220)
    def anchor(self,x,width,gap,outer):
        self.box=(x,width,gap,outer)
        self.update()
    def frame(self):
        if time.perf_counter()-self.tapped>=.16:self.animation.stop()
        self.update()
    def close(self):
        if self.hook:
            u.UnhookWinEvent(H(self.hook))
            self.hook=None
        for item in self.layers:item.destroy()
    def input(self,name,h,msg,wp,lp):
        if msg==c.WM_LBUTTONDOWN and name=='pet':
            w.SetCapture(h)
            self.drag=(w.GetCursorPos(),self.pet.geom[:2])
        elif msg==c.WM_MOUSEMOVE and self.drag and wp&1:
            (x,y),(a,b)=self.drag
            i,j=w.GetCursorPos()
            _,_,width,height=w.GetClientRect(self.host)
            n=self.pet.geom[2]
            a,b=max(0,min(width-n,a+i-x)),max(0,min(height-n,b+j-y))
            w.SetWindowPos(h,0,a,b,0,0,17)
            self.pet.geom=(a,b,n,n)
        elif msg==c.WM_LBUTTONUP:
            if self.drag:
                (x,y),_=self.drag
                self.drag=None
                w.ReleaseCapture()
                i,j=w.GetCursorPos()
                if abs(i-x)+abs(j-y)>5:
                    a,b,n,_=self.pet.geom
                    _,_,width,height=w.GetClientRect(self.host)
                    self.o.cfg.update(side="left" if a+n/2<width/2 else "right",y=b/max(1,height-n))
                    self.o.save()
                    self.update()
                    return
            if name=='bar':QTimer.singleShot(0,lambda:self.o.open(1))
            else:
                if name=='pet':
                    self.poke=time.time()+.26
                    self.tapped=time.perf_counter()
                    self.animation.start(12)
                    self.update()
                QTimer.singleShot(0,self.o.cycle)
        elif msg==c.WM_RBUTTONUP:QTimer.singleShot(0,lambda:self.o.open(0))
    def update(self):
        import observer as ui
        o=self.o
        if not w.IsWindow(self.host) or w.IsIconic(self.host):return
        self.last=w.GetClientRect(self.host)
        _,_,W,B=self.last
        dpi=u.GetDpiForWindow(self.host)/96 or 1
        if W<300 or B<220:
            for l in self.layers:l.hide()
            return
        now=time.time()
        s=o.s
        left=o.cfg["side"]=="left"
        n=min(W,B,round(o.cfg["size"]*dpi))
        y=int((B-n)*o.cfg.get("y",1))
        pose=4 if now<self.poke else 2 if o.waiting() else 1 if s.status=="思考中" else 3 if 0<now-s.complete<10 else 0
        pm=o.photo if not o.photo.isNull() else o.pet.frames[int(o.cfg["violet"])][pose]
        phase=min(1,(time.perf_counter()-self.tapped)/.16)
        angle=round(3.8*math.sin(phase*math.tau)*(1-phase),2)
        def sprite(p):
            if angle:
                p.translate(n*.5,n*.65)
                p.rotate(angle)
                p.translate(-n*.5,-n*.65)
            if left:p.translate(n,0);p.scale(-1,1)
            p.drawPixmap(0,0,n,n,pm)
        if not self.drag:
            self.pet.place(0 if left else W-n,y,n,n,(pm.cacheKey(),left,angle),sprite)
        for layer in reversed(self.layers):
            if layer.visible:
                if w.GetTopWindow(self.host) not in [l.h for l in self.layers]:
                    for q in self.layers:
                        if q.visible:w.SetWindowPos(q.h,0,0,0,0,0,19)
                break
        a,b=o.rates()
        scale=dpi*o.cfg['font']/10
        center=W//2
        room=W-n-18
        bottom=B-2
        maxheight=round(18*dpi)
        if self.box:
            start,bw,gap,outer=self.box
            if abs(W-outer)<max(80,outer*.35):
                center=round(start+bw/2+(W-outer)/2)
                room=min(room,bw-4)
                if 12*dpi<=gap<=60*dpi:
                    maxheight=min(maxheight,gap)
                    bottom=B-gap+maxheight
        scale=min(scale,room/448,maxheight/16)
        if o.cfg["bar"] and scale>=.75:
            ctx=s.ctx/s.capacity if s.capacity else 0
            items=(('上下文',ui.context(s),'#ffb36b' if ctx>=.8 else '#c4aaff',ctx),
                   ('Token',ui.compact(s.total),'#f0f0f6',None),
                   ('5h',ui.left(a),'#6ce0c2',a[0]/100 if ui.left(a)!='—' else 0),
                   ('每周',ui.left(b),'#83c5ff',b[0]/100 if ui.left(b)!='—' else 0))
            width,height=round(448*scale),round(16*scale)
            x=max(n+6 if left else 4,min(center-width//2,W-width-(6 if left else n+6)))
            self.bar.place(x,bottom-height,width,height,items,lambda p:draw_strip(p,width,height,scale,items))
        else:self.bar.hide()
        if o.until>0 and self.bubble.visible and w.WindowFromPoint(w.GetCursorPos())==self.bubble.h:
            o.until=max(o.until,now+1)
        if now>=o.until:
            self.bubble.hide()
            o.stage=0
        else:
            txt=o.bubble.text()
            width=min(W-n-4,int((o.bubble.sizeHint().width()+18)*dpi))
            height=min(B,round((o.bubble.sizeHint().height()+10)*dpi))
            def text(p):
                card(p,width,height,dpi,'#f1edff','#d7cbfa')
                p.setFont(font(round(13*dpi)))
                p.setPen(QColor('#282641'))
                p.drawText(QRectF(4,0,width-8,height),Qt.AlignCenter|Qt.TextWordWrap,txt)
            if width>50:self.bubble.place(n+3 if left else W-n-width-3,min(B-height,y+10),width,height,txt,text)


