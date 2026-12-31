"""Native Windows notification-area control for the local desktop process."""
import knowledge_spaces as spaces
import ctypes, math, os, threading, uuid
from ctypes import wintypes
import win32api, win32con as wc, win32gui as gui

def compass():
    # BGRA pixels for a small compass on the taskbar.
    raw=bytearray();mask=bytearray(128)
    for y in range(32):
        for x in range(32):
            u=x-15.5;v=y-15.5
            r=math.hypot(u,v)
            col=(9,117,96,255)
            if r>15.5:
                col=(0,0,0,0);mask[4*y+x//8]|=128>>(x%8)
            elif 11.1<r<12.4 or abs(u*.8-v*.6)/10+abs(u*.6+v*.8)/4<1:col=(220,255,231,255)
            if r<2:col=(251,184,92,255)
            red,green,blue,alpha=col;raw.extend((blue,green,red,alpha))
    make=ctypes.windll.user32.CreateIcon
    make.restype=wintypes.HICON
    make.argtypes=[wintypes.HINSTANCE,ctypes.c_int,ctypes.c_int,ctypes.c_ubyte,ctypes.c_ubyte,ctypes.c_void_p,ctypes.c_void_p]
    return make(None,32,32,1,32,bytes(mask),bytes(raw))

class Tray:
    callback=wc.WM_APP+71
    refresh=wc.WM_APP+72
    def __init__(self,app,show,exit_request):
        self.app=app;self.show=show;self.exit_request=exit_request
        self.ready=threading.Event();self.hwnd=None;self.error=None;self.added=False
        self.thread=threading.Thread(target=self.loop,name='shiwen-tray',daemon=True)
    def start(self):
        self.thread.start()
        return self.ready.wait(6) and self.added
    def notify(self,action):
        label='一线千寻 · '+spaces.active['name']+' · '+('探索已暂停' if self.app.paused else '后台在线' if self.app.synced else '等待窗口同步')
        gui.Shell_NotifyIcon(action,(self.hwnd,1,gui.NIF_ICON|gui.NIF_MESSAGE|gui.NIF_TIP,self.callback,self.icon,label))
        self.added=True
    def remind(self,count):
        if not self.hwnd or not self.added:raise OSError('tray unavailable')
        body=f'有 {count} 条个人提醒到时。打开「今日」查看。'
        gui.Shell_NotifyIcon(gui.NIM_MODIFY,(self.hwnd,1,gui.NIF_INFO,self.callback,
            self.icon,'一线千寻',body,10000,'一线千寻 · 今日',1))
    def update(self):
        if self.hwnd and self.added:gui.PostMessage(self.hwnd,self.refresh,0,0)
    def sign_in(self,change=False):
        try:
            from startup_link import shortcut
            key=spaces.entry_key(spaces.active['id'])
            current=shortcut(key)
            if change:
                message=('关闭登录时启动？' if current else '登录 Windows 后自动打开这个空间？已有的暂停状态不会改变。')
                if gui.MessageBox(self.hwnd,message,'一线千寻 · '+spaces.active['name'],wc.MB_YESNO|wc.MB_DEFBUTTON2)==wc.IDYES:
                    shortcut(key,not current)
                    if shortcut(key)==current:raise OSError()
            return current
        except Exception:
            if change:gui.MessageBox(self.hwnd,'无法核实快捷方式。请检查启动文件夹权限及同名文件。','一线千寻',wc.MB_ICONWARNING)
            return None
    def menu(self):
        menu=gui.CreatePopupMenu()
        try:
            state=self.app.status()
            gui.AppendMenu(menu,wc.MF_STRING,1,'打开一线千寻 · '+spaces.active['name'])
            gui.AppendMenu(menu,wc.MF_STRING,4,'后台管理')
            occupied=state['active']+state.get('roaming',0)+int(state.get('preflight',False))+sum(bool(state[k]) for k in ('editor','atlas','search'))+state['mind']+len(state['screening'])
            status='全局已暂停' if state['paused'] else state.get('waiting') or ('运行中' if occupied else '等待调度' if state['jobs'] else '空闲')
            gui.AppendMenu(menu,wc.MF_DISABLED|wc.MF_GRAYED,0,f"{status}    已开启课题 {state['jobs']}    执行中 {occupied}")
            gui.AppendMenu(menu,wc.MF_STRING,2,'恢复后台探索' if state['paused'] else '暂停后台探索')
            enabled=self.sign_in()
            gui.AppendMenu(menu,wc.MF_STRING|(wc.MF_CHECKED if enabled else 0),5,'登录 Windows 时打开此空间'+('（待检查）' if enabled is None else ''))
            gui.AppendMenu(menu,wc.MF_SEPARATOR,0,'')
            gui.AppendMenu(menu,wc.MF_STRING,3,'退出一线千寻后台')
            x,y=gui.GetCursorPos()
            gui.SetForegroundWindow(self.hwnd)
            gui.TrackPopupMenu(menu,wc.TPM_LEFTALIGN|wc.TPM_RIGHTBUTTON,x,y,0,self.hwnd,None)
            gui.PostMessage(self.hwnd,wc.WM_NULL,0,0)
        finally:gui.DestroyMenu(menu)
    def command(self,cmd):
        if cmd==1:self.show()
        elif cmd==2:self.app.pause_all(not self.app.paused);self.notify(gui.NIM_MODIFY)
        elif cmd==3:self.exit_request()
        elif cmd==4:self.show(control=True)
        elif cmd==5:self.sign_in(True)
    def proc(self,hwnd,msg,w,l):
        if msg==self.callback:
            if l in (wc.WM_LBUTTONDBLCLK,wc.WM_USER+5):self.command(1)
            elif l in (wc.WM_RBUTTONUP,wc.WM_CONTEXTMENU):self.menu()
        elif msg==wc.WM_COMMAND:self.command(w&65535)
        elif msg==self.created:self.notify(gui.NIM_ADD)
        elif msg==self.refresh:self.notify(gui.NIM_MODIFY)
        elif msg==wc.WM_CLOSE:gui.DestroyWindow(hwnd)
        elif msg==wc.WM_DESTROY:
            if self.added:
                try:gui.Shell_NotifyIcon(gui.NIM_DELETE,(hwnd,1))
                except gui.error:pass
            self.added=False;self.hwnd=None;gui.PostQuitMessage(0)
        elif msg==wc.WM_ENDSESSION:
            if w:self.exit_request()
        else:return gui.DefWindowProc(hwnd,msg,w,l)
        return 0
    def loop(self):
        inst=win32api.GetModuleHandle(None)
        klass=gui.WNDCLASS();klass.hInstance=inst
        klass.lpszClassName='ShiwenTray'+uuid.uuid4().hex
        klass.lpfnWndProc=self.proc
        try:
            self.created=gui.RegisterWindowMessage('TaskbarCreated')
            atom=gui.RegisterClass(klass)
            self.hwnd=gui.CreateWindow(atom,'一线千寻后台',0,0,0,0,0,0,0,inst,None)
            try:
                from window_brand import ICON
                self.icon=gui.LoadImage(0,str(ICON),wc.IMAGE_ICON,32,32,wc.LR_LOADFROMFILE)
            except Exception:self.icon=compass()
            if not self.icon:raise OSError('tray icon')
            self.notify(gui.NIM_ADD)
            self.ready.set()
            gui.PumpMessages()
        except Exception as ex:
            self.error=type(ex).__name__
        finally:
            self.ready.set()
            if self.hwnd:gui.DestroyWindow(self.hwnd)
            if getattr(self,'icon',None):gui.DestroyIcon(self.icon)
            try:gui.UnregisterClass(klass.lpszClassName,inst)
            except gui.error:pass
    def close(self):
        if self.hwnd:gui.PostMessage(self.hwnd,wc.WM_CLOSE,0,0)
        self.thread.join(timeout=3)

