"""Associate shortcuts with the app window. Never change shortcuts pointing elsewhere."""
from pathlib import Path
import sys

def apply(root, folders, uninstall):
    from win32com.shell import shell
    from win32com.propsys import propsys,pscon
    import pythoncom
    beta=(root/'channel.txt').is_file() and (root/'channel.txt').read_text().strip()=='beta'
    title='一线千寻 Beta' if beta else '一线千寻'
    for folder in folders:
        for path in folder.glob('一线千寻*.lnk'):
            if path.stem!=title and not (uninstall and path.stem.startswith(title+'-')):continue
            try:
                link=pythoncom.CoCreateInstance(shell.CLSID_ShellLink,None,pythoncom.CLSCTX_INPROC_SERVER,shell.IID_IShellLink)
                file=link.QueryInterface(pythoncom.IID_IPersistFile)
                file.Load(str(path),0 if uninstall else 2)
                if Path(link.GetPath(4)[0])!=root/'一线千寻.exe':continue
                if uninstall:
                    path.unlink()
                else:
                    prop=link.QueryInterface(propsys.IID_IPropertyStore)
                    prop.SetValue(pscon.PKEY_AppUserModel_ID,propsys.PROPVARIANTType('OneThread.Desktop.Beta' if beta else 'OneThread.Desktop'))
                    file.Save(str(path),1)
            except (OSError,pythoncom.com_error):continue

if __name__=='__main__':
    from win32com.shell import shell,shellcon
    ids=[shellcon.CSIDL_PROGRAMS,shellcon.CSIDL_DESKTOPDIRECTORY,shellcon.CSIDL_STARTUP]
    paths=[shell.SHGetFolderPath(0,i,None,0) for i in ids]
    apply(Path(__file__).resolve().parent,[Path(p) for p in paths if p],sys.argv[1]=='uninstall')
