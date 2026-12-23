"""Per-pixel Windows child surfaces, attached directly to the Codex client."""
import ctypes as ct
from ctypes import wintypes as wt
import time,math
import win32gui as w, win32con as c, win32api
from PySide6.QtCore import Qt,QRectF,QTimer
from PySide6.QtGui import QImage,QPainter,QColor,QFont,QPen,QFontMetricsF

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

def draw_strip(p,W,H,scale,values,bg,hover):
    base=QColor(*bg)
    dark=base.lightness()<136
    fg=QColor('#d4d4d4' if dark else '#404040')
    dim=QColor('#ababab' if dark else '#656565')
    faint=QColor(255,255,255,45) if dark else QColor(0,0,0,40)
    p.fillRect(0,0,W,H,base)
    if hover:
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(255,255,255,16) if dark else QColor(0,0,0,12))
        p.drawRoundedRect(QRectF(0,0,W,H),7*scale,7*scale)
    p.scale(scale,scale)
    h=H/scale
    x=0
    for index,(label,value,progress) in enumerate(values):
        size={'上下文':116,'Token':110,'5h':76,'每周':86}[label]
        if index:
            p.setPen(faint)
            p.drawLine(x,round(h/2)-5,x,round(h/2)+5)
        accent=QColor('#f1b562' if dark else '#945104') if index==0 and progress>=.8 else dim
        if index==0:
            a=QRectF(8,h/2-5.5,11,11)
            p.setPen(QPen(faint,1.7))
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(a)
            p.setPen(QPen(accent,1.7,Qt.SolidLine,Qt.RoundCap))
            p.drawArc(a,90*16,-round(5760*min(1,max(0,progress))))
        p.setFont(font(12))
        p.setPen(dim)
        p.drawText(QRectF(x+(25 if index==0 else 11),0,40,h),Qt.AlignVCenter,label)
        p.setPen(accent if index==0 and progress>=.8 else fg)
        p.drawText(QRectF(x+20,0,size-31,h),Qt.AlignRight|Qt.AlignVCenter,value)
        x+=size

def palette(dark):
    return (("#242424","#484848","#f4f4f4","#b4b4b4","#404040","#55cba5","#ecae59","#83b6fa")
            if dark else ("#ffffff","#dcdcdc","#222222","#646464","#ececec","#119570","#b96b13","#387bce"))

def usage_rows(s,a,b):
    import observer as ui
    def quota(label,w):
        if not w:return (label,"—","暂无数据",None)
        if w[1] and w[1]<=time.time():return (label,"—","等待更新",None)
        m=math.ceil((w[1]-time.time())/60)
        if m>=1440:period=f"{m//1440} 天 {m%1440//60} 小时"
        elif m>=60:period=f"{m//60} 小时 {m%60} 分"
        else:period=f"{m} 分钟"
        return (label,ui.left(w),period+"后重置" if w[1] else "重置时间未知",w[0]/100)
    ctx=s.ctx/s.capacity if s.capacity else None
    return (quota("5 小时剩余",a),quota("每周剩余",b),
            ("上下文已用",ui.context(s),f"{ui.compact(s.ctx)} / {ui.compact(s.capacity)}" if s.capacity else "暂无数据",ctx))

def draw_usage(p,scale,rows,total,dark):
    bg,edge,fg,dim,track,green,amber,blue=palette(dark)
    p.scale(scale,scale)
    card(p,324,204,1,bg,edge)
    def label(x,y,width,text,color,size=13,bold=False,right=False):
        p.setFont(font(size,bold))
        p.setPen(QColor(color))
        align=Qt.AlignRight if right else Qt.AlignLeft
        p.drawText(QRectF(x,y,width,22),align|Qt.AlignVCenter,text)
    for k,(name,value,info,fraction) in enumerate(rows):
        y=13+k*49
        tint=blue if k==2 else (amber if fraction is not None and fraction<.35 else green)
        label(18,y,78,name,fg)
        label(97,y,62,value,fg,14,True)
        label(158,y,148,info,dim,12,right=True)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(track))
        p.drawRoundedRect(QRectF(18,y+28,288,6),3,3)
        if fraction is not None and fraction>0:
            p.setBrush(QColor(tint))
            p.drawRoundedRect(QRectF(18,y+28,max(2,288*min(1,fraction)),6),3,3)
    p.setPen(QColor(track))
    p.drawLine(18,161,306,161)
    label(18,171,125,"本次会话累计",dim,12)
    label(130,171,176,total+" Token",fg,13,True,True)

def dock_after_drag(W, B, pet, dpi):
    """Prefer the bottom when released near it and otherwise dock to a side."""
    x, y, n, _ = pet
    dx, dy = max(0, W-n), max(0, B-n)
    x, y = min(dx, max(0, x)), min(dy, max(0, y))
    side = "left" if 2*x < dx else "right"
    if dy-y <= max(round(36*dpi), round(n*.25)):
        side = "bottom"
    return dict(side=side, x=x/max(1, dx), y=y/max(1, dy))


def dock_position(W, B, n, cfg):
    if cfg["side"] == "bottom":
        return round((W-n)*cfg.get("x", .5)), B-n
    return (0 if cfg["side"]=="left" else W-n), int((B-n)*cfg.get("y", 1))


def facing(cfg):
    if cfg["side"] == "bottom":
        return -1 if cfg.get("x", .5)<.5 else 1
    return -1 if cfg["side"]=="left" else 1


def bubble_rect(W,B,pet,dpi,content_height=204):
    """Choose the side using the full usage card, even for one-line captions."""
    x,y,n,_=pet
    gap=round(8*dpi)
    scale=min(dpi,(W-2*gap)/324,(B-2*gap)/204)
    width,full=round(324*scale),round(204*scale)
    height=round(content_height*scale)
    # Interpolate between the docked edges so both views follow a drag.
    fraction=max(0,min(1,x/max(1,W-n)))
    bx=gap+round((W-width-2*gap)*fraction)
    if y>=full+2*gap:
        by=y-gap-height
    elif B-y-n>=full+2*gap:
        by=y+n+gap
    elif x>=width+2*gap or W-x-n>=width+2*gap:
        bx=x-width-gap if x>=W-x-n else x+n+gap
        by=max(gap,min(B-full-gap,y))
    else:
        # Small windows may have no free side. Keep the card in the client.
        by=B-gap-height if y+n/2<B/2 else gap+full-height
    return bx,by,width,height,scale


def sample_color(pos):
    """A pixel may be unavailable during a display transition. Keep the last color."""
    try:
        dc=w.GetDC(0)
        try:
            return w.GetPixel(dc,*pos)
        finally:
            w.ReleaseDC(0,dc)
    except w.error:
        return None


def caption_layout(txt):
    flags=Qt.AlignCenter|Qt.TextWrapAnywhere
    metrics=QFontMetricsF(font(13))
    rect=QRectF(0,0,288,204)
    def measure(s):
        return math.ceil(metrics.boundingRect(rect,flags,s).height())+28
    height=measure(txt)
    if height>204:
        lo,hi=0,len(txt)
        while hi-lo>1:
            mid=(lo+hi)//2
            if measure(txt[:mid]+"…")<=204:lo=mid
            else:hi=mid
        txt=txt[:lo]+"…"
        height=measure(txt)
    return txt,max(50,height),flags


class StableSlot:
    """Keep a confirmed gap through transient UI Automation misses."""
    def __init__(self):
        self.current=None
        self.pending=None
        self.misses=0

    @staticmethod
    def near(a,b):
        return a and b and a[3]==b[3] and all(abs(x-y)<=3 for x,y in zip(a,b))

    def observe(self,slot):
        if not slot:
            self.misses+=1
            self.pending=None
            if self.misses>=3:self.current=None
            return
        self.misses=0
        if self.near(self.current,slot):
            self.pending=None
        elif not self.current or self.current[3]!=slot[3] or self.near(self.pending,slot):
            self.current=slot
            self.pending=None
        else:
            self.pending=slot

    def layout(self,W,B,dpi,font_size):
        if not self.current:return
        start,gap,offset,outer=self.current
        if not 12*dpi<offset<B-12*dpi:return
        if outer!=W:
            # Keep the strip centered through the resize until UIA catches up.
            if abs(W-outer)>outer*.25:return
            start+=round((W-outer)/2)
            if start<0 or start+gap>W:return
        room=gap-round(24*dpi)
        if room<184*dpi:return
        count=4 if room>=330*dpi else 3 if room>=237*dpi else 2
        units={4:388,3:278,2:192}[count]
        scale=min(dpi*font_size/10,room/units,1.5*dpi)
        width,height=round(units*scale),round(24*dpi)
        return start+(gap-width)//2,B-offset-height//2,width,height,scale,count


class Hud:
    def __init__(self,panel):
        self.o=panel
        self.host=panel.host
        self.drag=None
        self.poke=0
        self.slot=StableSlot()
        self.pending_bg=None
        self.bg=(32,32,32)
        self.sample_at=0
        panel.approval.slot.connect(self.set_slot)
        self.tapped=0
        self.flipped=0
        self.facing=facing(panel.cfg)
        self.flip_from=self.facing
        self.dragged=False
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
            self.o.approval.wake.set()
    def set_slot(self,start,width,offset,outer):
        valid=start>=0 and width>0 and start+width<=outer and offset>0
        old=self.slot.current
        self.slot.observe((start,width,offset,outer) if valid else None)
        if self.slot.current!=old:self.update()
    def flip_scale(self):
        t=min(1.,(time.perf_counter()-self.flipped)/.20)
        return self.flip_from+(self.facing-self.flip_from)*(.5-.5*math.cos(t*math.pi))
    def face(self,direction):
        if direction==self.facing:return
        self.flip_from=self.flip_scale()
        self.facing=direction
        self.flipped=time.perf_counter()
        self.animation.start(12)
    def frame(self):
        if time.perf_counter()>=max(self.tapped+.16,self.flipped+.20):self.animation.stop()
        self.update()
    def close(self):
        if self.hook:
            u.UnhookWinEvent(H(self.hook))
            self.hook=None
        for item in self.layers:item.destroy()
    def input(self,name,h,msg,wp,lp):
        if msg==c.WM_LBUTTONDOWN and name=='pet':
            w.SetCapture(h)
            self.dragged=False
            self.drag=(w.GetCursorPos(),self.pet.geom[:2])
        elif msg==c.WM_MOUSEMOVE and self.drag and wp&1:
            (x,y),(a,b)=self.drag
            i,j=w.GetCursorPos()
            if not self.dragged and abs(i-x)+abs(j-y)<=5:return
            self.dragged=True
            _,_,width,height=w.GetClientRect(self.host)
            n=self.pet.geom[2]
            a,b=max(0,min(width-n,a+i-x)),max(0,min(height-n,b+j-y))
            w.SetWindowPos(h,0,a,b,0,0,17)
            self.pet.geom=(a,b,n,n)
            self.face(-1 if a+n/2<width/2 else 1)
        elif msg==c.WM_LBUTTONUP:
            if self.drag:
                (x,y),_=self.drag
                self.drag=None
                w.ReleaseCapture()
                i,j=w.GetCursorPos()
                if self.dragged or abs(i-x)+abs(j-y)>5:
                    _,_,width,height=w.GetClientRect(self.host)
                    dpi=u.GetDpiForWindow(self.host)/96 or 1
                    self.o.cfg.update(dock_after_drag(width,height,self.pet.geom,dpi))
                    self.face(facing(self.o.cfg))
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
        elif msg==c.WM_RBUTTONUP:
            if name=='pet':QTimer.singleShot(0,self.o.toggle_details)
            else:QTimer.singleShot(0,lambda:self.o.open(0))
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
        n=min(W,B,round(o.cfg["size"]*dpi))
        pose=4 if now<self.poke else 2 if o.waiting() else 1 if s.status=="思考中" else 3 if 0<now-s.complete<10 else 0
        pm=o.photo if not o.photo.isNull() else o.frames[pose]
        flip=round(self.flip_scale(),3)
        phase=min(1.,(time.perf_counter()-self.tapped)/.16)
        angle=round(3.8*math.sin(phase*math.tau)*(1-phase),2)
        def sprite(p):
            p.translate(n*.5,n*.65)
            p.rotate(angle)
            p.scale(math.copysign(max(.045,abs(flip)),flip),1)
            p.translate(-n*.5,-n*.65)
            p.drawPixmap(0,0,n,n,pm)
        px,py=self.pet.geom[:2] if self.drag else dock_position(W,B,n,o.cfg)
        self.pet.place(px,py,n,n,(pm.cacheKey(),flip,angle),sprite)
        for layer in reversed(self.layers):
            if layer.visible:
                if w.GetTopWindow(self.host) not in [l.h for l in self.layers]:
                    for q in self.layers:
                        if q.visible:w.SetWindowPos(q.h,0,0,0,0,0,19)
                break
        a,b=o.rates()
        layout=self.slot.layout(W,B,dpi,o.cfg['font'])
        if o.cfg["bar"] and layout:
            x,ybar,width,height,scale,count=layout
            ctx=s.ctx/s.capacity if s.capacity else 0
            items=(('上下文',ui.context(s),ctx),('Token',ui.compact(s.total),None),
                   ('5h',ui.left(a),None),('每周',ui.left(b),None))
            if count<4:items=(items[0],)+items[2:count+1]
            if now>=self.sample_at:
                self.sample_at=now+1
                pos=w.ClientToScreen(self.host,(max(0,x-4),ybar+height//2))
                if w.GetAncestor(w.WindowFromPoint(pos),2)==self.host:
                    rgb=sample_color(pos)
                    if rgb is not None:
                        pixel=tuple((rgb>>shift)&255 for shift in (0,8,16))
                        if 0<=rgb<=0xffffff and max(pixel)-min(pixel)<20 and pixel!=(25,24,25):
                            if pixel==self.pending_bg or not self.bar.visible:
                                self.bg=pixel
                            self.pending_bg=pixel
            hover=w.WindowFromPoint(w.GetCursorPos())==self.bar.h
            self.bar.place(x,ybar,width,height,(items,self.bg,hover),
                           lambda p:draw_strip(p,width,height,scale,items,self.bg,hover))
        else:self.bar.hide()
        if o.until>0 and self.bubble.visible and w.WindowFromPoint(w.GetCursorPos())==self.bubble.h:
            o.until=max(o.until,now+1)
        if now>=o.until:
            self.bubble.hide()
            o.stage=0
        else:
            txt=o.caption
            dark=QColor(*self.bg).lightness()<136
            bg,edge,fg,*_=palette(dark)
            if o.stage==1 and txt.startswith("5h  "):
                rows=usage_rows(s,a,b)
                total=ui.compact(s.total)
                bx,by,width,height,scale=bubble_rect(W,B,self.pet.geom,dpi)
                self.bubble.place(bx,by,width,height,(rows,total,dark),
                    lambda p:draw_usage(p,scale,rows,total,dark))
                return
            txt,lines_height,flags=caption_layout(txt)
            bx,by,width,height,scale=bubble_rect(W,B,self.pet.geom,dpi,lines_height)
            def text(p):
                p.scale(scale,scale)
                card(p,324,lines_height,1,bg,edge)
                p.setFont(font(13))
                p.setPen(QColor(fg))
                p.drawText(QRectF(18,0,288,lines_height),flags,txt)
            self.bubble.place(bx,by,width,height,(txt,dark),text)
