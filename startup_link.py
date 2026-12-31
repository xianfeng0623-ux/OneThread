"""Optional per-user sign-in shortcut, changed only by the native tray menu."""
from pathlib import Path
import re
import subprocess
import sys
import uuid
import install_layout


def shortcut(space, enable=None, *, folder=None):
    from win32com.shell import shell, shellcon
    import pythoncom
    if not re.fullmatch(r'[a-zA-Z0-9_-]{1,64}',space):
        raise ValueError('知识空间标识无效')
    if folder is None:
        directory=shell.SHGetFolderPath(0,shellcon.CSIDL_STARTUP,None,0)
        if not directory:raise OSError('startup folder unavailable')
        folder=Path(directory)
    dest=folder/(('一线千寻 Beta-' if install_layout.CHANNEL=='beta' else '一线千寻-')+space+'.lnk')
    script=install_layout.ENTRY
    start,*options=install_layout.desktop_command(space)
    exe=Path(start)
    args=subprocess.list2cmdline(options)
    label='一线千寻 · 登录后打开 · '+space
    pythoncom.CoInitialize()
    try:
        link=pythoncom.CoCreateInstance(shell.CLSID_ShellLink,None,
            pythoncom.CLSCTX_INPROC_SERVER,shell.IID_IShellLink)
        file=link.QueryInterface(pythoncom.IID_IPersistFile)
        if dest.exists():
            file.Load(str(dest))
            if link.GetDescription()!=label or link.GetArguments()!=args or Path(link.GetPath(4)[0])!=exe:
                raise ValueError('发现同名快捷方式，未覆盖')
            if enable is False:
                dest.unlink()
                return False
            return True
        if enable is not True:return False
        if not exe.is_file() or not script.is_file():
            raise OSError('desktop entry unavailable')
        link.SetPath(str(exe))
        link.SetArguments(args)
        link.SetWorkingDirectory(str(script.parent))
        link.SetIconLocation(str(install_layout.ROOT/'onethread.ico'),0)
        link.SetDescription(label)
        temp=folder/(uuid.uuid4().hex+'.tmp')
        try:
            file.Save(str(temp),1)
            temp.rename(dest)
        finally:
            temp.unlink(missing_ok=True)
        return True
    finally:
        pythoncom.CoUninitialize()
