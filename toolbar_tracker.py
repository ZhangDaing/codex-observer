"""Track the two composer buttons on a worker thread in the manual Windows HUD."""
import re
import time
from threading import Event

import comtypes
from comtypes.client import GetModule, CreateObject
from PySide6.QtCore import QThread, Signal
import win32gui as win

PERMISSION = re.compile(r"^(更改权限|帮我批准|权限模式|Change permissions|Approve for me|Permissions)(\s|$)", re.I)
MODEL = re.compile(r"^(gpt[-\s]|o[134]\b|模型|切换模型|选择模型|auto\b|model\b|select model\b|switch model\b)", re.I)
APPROVE = re.compile(r"^(允许一次|仅允许一次|允许本次|批准一次|仅此一次|允许此操作|Allow once|Approve once|Allow this time|Yes, proceed|是，继续|提交答案)$", re.I)
ERRORS = (OSError, comtypes.COMError, AttributeError, ValueError, win.error)


def measure(bounds, left, right):
    x,y,end,bottom = bounds
    a,b,c,d = left
    e,f,g,h = right
    mid = (b+d)//2
    if not (x <= a < c <= e < g <= end and y < b < d <= bottom and f < mid < h):
        return
    if abs(mid-(f+h)//2)>max(4,(d-b)//4) or mid<y+(bottom-y)*.35:
        return
    return c-x, e-c, bottom-mid, end-x


def rect(element):
    r = element.CurrentBoundingRectangle
    return r.left, r.top, r.right, r.bottom


def chat_title(root,api,toolbar,button):
    bar=root.FindFirst(api.TreeScope_Descendants,toolbar)
    if bar and (bar.CurrentName or "").casefold() in ("聊天工具栏","chat toolbar","thread toolbar","conversation toolbar"):
        node=bar.FindFirst(api.TreeScope_Descendants,button)
        if node and not node.CurrentIsOffscreen:return node.CurrentName or ""
    return ""


class Tracker(QThread):
    changed = Signal(bool)
    title = Signal(str)
    slot = Signal(int,int,int,int)

    def __init__(self):
        super().__init__()
        self.wake = Event()

    def run(self):
        comtypes.CoInitializeEx(comtypes.COINIT_MULTITHREADED)
        try:
            api = GetModule("UIAutomationCore.dll")
            client = CreateObject(api.CUIAutomation, interface=api.IUIAutomation)
            self.track(client, api)
        finally:
            comtypes.CoUninitialize()

    def track(self, client, api):
        toolbar = client.CreatePropertyCondition(api.UIA_ControlTypePropertyId, api.UIA_ToolBarControlTypeId)
        last_title = None
        title_at = 0
        button = client.CreatePropertyCondition(api.UIA_ControlTypePropertyId, api.UIA_ButtonControlTypeId)
        edit = client.CreatePropertyCondition(api.UIA_ControlTypePropertyId, api.UIA_EditControlTypeId)
        root = pair = None
        scan_at = 0
        missing_since = None
        confirmed = shrinking = None
        while not self.isInterruptionRequested() and win.IsWindow(self.handle):
            self.wake.clear()
            delay = .14
            try:
                if win.IsIconic(self.handle) or not win.IsWindowVisible(self.handle):
                    delay = .5
                    continue
                if root is None:
                    root = client.ElementFromHandle(self.handle)
                bounds = rect(root)
                now = time.monotonic()
                if now >= title_at:
                    title_at=now+.45
                    try:
                        title=chat_title(root,api,toolbar,button)
                        if title!=last_title:
                            self.title.emit(title)
                            last_title=title
                    except ERRORS:
                        pass
                if pair is None or now >= scan_at:
                    nodes = root.FindAll(api.TreeScope_Descendants, button)
                    permissions, models = [], []
                    awaiting = False
                    for i in range(nodes.Length):
                        try:
                            node = nodes.GetElement(i)
                            name = node.CurrentName or ""
                            if PERMISSION.match(name):
                                if not node.CurrentIsOffscreen:
                                    permissions.append((node,rect(node)))
                            elif MODEL.match(name):
                                if not node.CurrentIsOffscreen:
                                    models.append((node,rect(node)))
                            elif APPROVE.match(name) and not node.CurrentIsOffscreen:
                                awaiting = True
                        except ERRORS:
                            continue
                    self.changed.emit(awaiting)
                    candidates = [(a,b) for a,ra in permissions for b,rb in models if measure(bounds,ra,rb)]
                    if candidates:
                        pair = min(candidates, key=lambda p: (-rect(p[0])[3], rect(p[1])[0]))
                    scan_at = now+6.5
                if pair:
                    # Only these two controls can resize the strip. A candidate list,
                    # send button or transient menu cannot become its right boundary.
                    if not any(item.CurrentIsOffscreen for item in pair):
                        result = measure(bounds, rect(pair[0]), rect(pair[1]))
                        if result and bounds == rect(root):
                            missing_since = None
                            # A transient button expansion should not collapse the
                            # strip. Resizing the host skips this grace period.
                            if confirmed and confirmed[3] == result[3] and result[1] < confirmed[1]-8:
                                if shrinking is None:
                                    shrinking = now
                                if now-shrinking < .32:
                                    continue
                            shrinking = None
                            confirmed = result
                            self.slot.emit(*result)
                            continue
                    pair = None
                    continue
                # During composition Chromium can rebuild both button nodes.
                # Keep the last confirmed gap while the editor still exists.
                edits = root.FindAll(api.TreeScope_Descendants, edit)
                if any("ProseMirror" in (node.CurrentClassName or "") and not node.CurrentIsOffscreen
                       for node in (edits.GetElement(i) for i in range(edits.Length))):
                    missing_since = None
                elif missing_since is None:
                    missing_since = now
                elif now-missing_since > 2:
                    confirmed = shrinking = None
                    self.slot.emit(0,0,0,0)
                delay = .55
            except ERRORS:
                root = pair = None
                delay = .25
            finally:
                self.wake.wait(delay)
