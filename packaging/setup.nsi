Unicode true
RequestExecutionLevel user
SetCompressor /FINAL zlib
Name "@NAME@"
OutFile "@OUT@"
InstallDir "$LOCALAPPDATA\Programs\@FAMILY@"
VIProductVersion "@VERSION@.0"
VIAddVersionKey "ProductName" "@NAME@"
VIAddVersionKey "FileDescription" "@NAME@ Windows x64 安装程序"
VIAddVersionKey "FileVersion" "@VERSION@"
VIAddVersionKey "LegalCopyright" "@NAME@"
!include "MUI2.nsh"
!include "x64.nsh"
!define REG "Software\Microsoft\Windows\CurrentVersion\Uninstall\@FAMILY@"
!define MUI_ICON "@ICON@"
!define MUI_UNICON "@ICON@"
!define MUI_ABORTWARNING
!define MUI_WELCOMEPAGE_TEXT "将为当前用户安装@NAME@。请预留至少 4 GB 空间。$\r$\n$\r$\n升级前请先从系统托盘退出后台。首次打开可选择新手模式，接入自己的模型体验真实调查。也可以选择高级模式跳过引导，稍后在设置中配置。"
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_INSTFILES
!define MUI_FINISHPAGE_RUN "$INSTDIR\一线千寻.exe"
!define MUI_FINISHPAGE_RUN_TEXT "打开@NAME@"
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "SimpChinese"

!macro CheckBusy
 IfFileExists "$INSTDIR\components\python\python312.dll" 0 checked
 System::Call 'kernel32::CreateFileW(w "$INSTDIR\components\python\python312.dll", i 0x40000000, i 0, p 0, i 3, i 0, p 0) p.r0'
 StrCmp $0 -1 locked
 System::Call 'kernel32::CloseHandle(p r0)'
 Goto checked
 locked:
 MessageBox MB_OK|MB_ICONSTOP "请先从系统托盘退出@NAME@后台，再重试。" /SD IDOK
 SetErrorLevel 2
 Abort
 checked:
!macroend

Function .onInit
 ${IfNot} ${RunningX64}
   MessageBox MB_OK|MB_ICONSTOP "需要 64 位 Windows。" /SD IDOK
   Abort
 ${EndIf}
FunctionEnd

Section "@NAME@"
 SetShellVarContext current
 IfFileExists "$INSTDIR\.onethread-install" ready
 IfFileExists "$INSTDIR\*.*" 0 ready
 MessageBox MB_OK|MB_ICONSTOP "目标目录已被占用，请检查 $INSTDIR。" /SD IDOK
 SetErrorLevel 3
 Abort
 ready:
 !insertmacro CheckBusy
 SetOutPath "$INSTDIR"
 FileOpen $0 "$INSTDIR\.onethread-install" w
 FileWrite $0 "@FAMILY@ @VERSION@"
 FileClose $0
 !include "files.nsh"
 SetOutPath "$INSTDIR"
 WriteUninstaller "$INSTDIR\Uninstall.exe"
 StrCmp $INSTDIR "$LOCALAPPDATA\Programs\@FAMILY@" 0 done
 IfFileExists "$SMPROGRAMS\@NAME@.lnk" +2
 CreateShortcut "$SMPROGRAMS\@NAME@.lnk" "$INSTDIR\一线千寻.exe" "" "$INSTDIR\一线千寻.exe" 0
 IfFileExists "$DESKTOP\@NAME@.lnk" +2
 CreateShortcut "$DESKTOP\@NAME@.lnk" "$INSTDIR\一线千寻.exe" "" "$INSTDIR\一线千寻.exe" 0
 nsExec::ExecToLog '"$INSTDIR\components\python\python.exe" -I -B "$INSTDIR\installer_links.py" install'
 Pop $0
 WriteRegStr HKCU "${REG}" "DisplayName" "@NAME@"
 WriteRegStr HKCU "${REG}" "DisplayVersion" "@VERSION@"
 WriteRegStr HKCU "${REG}" "DisplayIcon" "$INSTDIR\一线千寻.exe,0"
 WriteRegStr HKCU "${REG}" "InstallLocation" "$INSTDIR"
 WriteRegStr HKCU "${REG}" "UninstallString" '"$INSTDIR\Uninstall.exe"'
 WriteRegDWORD HKCU "${REG}" "NoModify" 1
 WriteRegDWORD HKCU "${REG}" "NoRepair" 1
 done:
SectionEnd

Section "Uninstall"
 SetShellVarContext current
 IfFileExists "$INSTDIR\.onethread-install" +2
 Abort
 !insertmacro CheckBusy
 StrCmp $INSTDIR "$LOCALAPPDATA\Programs\@FAMILY@" 0 local
 DeleteRegKey HKCU "${REG}"
 nsExec::ExecToLog '"$INSTDIR\components\python\python.exe" -I -B "$INSTDIR\installer_links.py" uninstall'
 Pop $0
 local:
 SetOutPath "$TEMP"
 !include "remove.nsh"
 Delete "$INSTDIR\.onethread-install"
 Delete "$INSTDIR\Uninstall.exe"
 RMDir "$INSTDIR"
SectionEnd
