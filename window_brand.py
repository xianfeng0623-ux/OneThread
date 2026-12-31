"""Apply the product icon only to this application's dedicated Edge profile."""
from pathlib import Path
import sys,time,threading,subprocess,knowledge_spaces as spaces
import install_layout

ROOT=Path(__file__).resolve().parent
ICON=ROOT/'onethread.ico' if (ROOT/'onethread.ico').is_file() else ROOT/'shiwen.ico'

def own_windows():
    import win32gui as gui,win32process,win32com.client
    candidates=[]
    def visit(h,_):
        if gui.GetClassName(h)=='Chrome_WidgetWin_1' and gui.GetWindowText(h).startswith('一线千寻 · '):
            candidates.append((h,win32process.GetWindowThreadProcessId(h)[1]))
    gui.EnumWindows(visit,None)
    if not candidates:return []
    wmi=win32com.client.GetObject('winmgmts:')
    profile=str(spaces.runtime/'edge').lower()
    result=[]
    for h,pid in candidates:
        for pr in wmi.ExecQuery('SELECT CommandLine,Name FROM Win32_Process WHERE ProcessId='+str(pid)):
            cmd=str(pr.CommandLine or '').lower().replace('"','')
            if pr.Name.lower()=='msedge.exe' and '--user-data-dir='+profile+' ' in cmd+' ':result.append(h)
    return result

def update(h):
    import ctypes,win32con as wc,win32gui as gui
    from win32com.propsys import propsys as ps,pscon as pc
    # Shared handles remain valid while the viewer is open.
    for slot,size in [(1,48),(0,16)]:
        icon=gui.LoadImage(0,str(ICON),wc.IMAGE_ICON,size,size,wc.LR_LOADFROMFILE|wc.LR_SHARED)
        gui.SendMessageTimeout(h,wc.WM_SETICON,slot,icon,wc.SMTO_ABORTIFHUNG,1000)
    store=ps.SHGetPropertyStoreForWindow(h,ps.IID_IPropertyStore)
    cmd=subprocess.list2cmdline(install_layout.desktop_command(spaces.entry_key(spaces.active['id'])))
    # The legacy Shiwen ID resolves to Windows' cached green taskbar shortcut.
    # Keep the source build separate from the installed user's profile.
    family='OneThread.Desktop.Beta' if install_layout.CHANNEL=='beta' else 'OneThread.Desktop' if install_layout.RELEASE else 'OneThread.Desktop.Local'
    appid=family+('' if spaces.active==spaces.PRIMARY else '.'+spaces.active['id'])
    for key,val in [(pc.PKEY_AppUserModel_RelaunchCommand,cmd),
                    (pc.PKEY_AppUserModel_RelaunchDisplayNameResource,'一线千寻'),
                    (pc.PKEY_AppUserModel_RelaunchIconResource,str(ICON)+',0'),
                    (pc.PKEY_AppUserModel_ID,appid)]:
        store.SetValue(key,ps.PROPVARIANTType(val))
    store.Commit()

def refresh():
    def worker():
        import pythoncom
        pythoncom.CoInitialize()
        try:
            for delay in [1,2,4,8]:
                time.sleep(delay)
                for hwnd in own_windows():
                    try:update(hwnd)
                    except Exception:pass
        except Exception:pass
        finally:pythoncom.CoUninitialize()
    threading.Thread(target=worker,daemon=True,name='shiwen-brand').start()

