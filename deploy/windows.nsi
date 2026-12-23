Unicode true
!include "x64.nsh"
!include "MUI2.nsh"
!define PW_EDITION "Platewise Offline"
!define PW_BASENAME "Platewise-Setup"
!include "version.nsh"
InstallDir "$PROGRAMFILES64\Platewise"
RequestExecutionLevel admin
SetCompressor zlib
!define REGKEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\Platewise"
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "English"
Function .onInit
  ${IfNot} ${RunningX64}
    Abort
  ${EndIf}
  SetRegView 64
  SetShellVarContext all
FunctionEnd
Section
  InitPluginsDir
  SetOutPath "$PLUGINSDIR"
  File "../.bench/vcredist.exe"
  ExecWait '"$PLUGINSDIR\vcredist.exe" /install /quiet /norestart' $0
  StrCmp $0 0 ready
  StrCmp $0 1638 ready
  StrCmp $0 3010 0 failed
  SetRebootFlag true
ready:
  SetOutPath "$INSTDIR"
  File /r "../.bench/windows/*"
  WriteUninstaller "$INSTDIR\Uninstall.exe"
  WriteRegStr HKLM "${REGKEY}" "DisplayName" "Platewise Offline (x64)"
  WriteRegStr HKLM "${REGKEY}" "DisplayVersion" "${PW_VERSION}"
  WriteRegStr HKLM "${REGKEY}" "UninstallString" '"$INSTDIR\Uninstall.exe"'
  WriteRegStr HKLM "${REGKEY}" "QuietUninstallString" '"$INSTDIR\Uninstall.exe" /S'
  nsExec::ExecToLog '"$INSTDIR\.venv\python.exe" -X utf8 -B "$INSTDIR\offline_check.py"'
  Pop $0
  StrCmp $0 0 0 failed
  CreateShortcut "$SMPROGRAMS\Platewise.lnk" "$INSTDIR\launch.cmd" "" "$INSTDIR\static\platewise.ico"
  CreateShortcut "$DESKTOP\Platewise.lnk" "$INSTDIR\launch.cmd" "" "$INSTDIR\static\platewise.ico"
  Goto done
failed:
  MessageBox MB_ICONSTOP "Platewise setup check failed ($0). Review installation details and restart if required." /SD IDOK
  SetErrorLevel 1
  Abort
done:
SectionEnd
Section "Uninstall"
  SetRegView 64
  SetShellVarContext all
  Delete "$DESKTOP\Platewise.lnk"
  Delete "$SMPROGRAMS\Platewise.lnk"
  !include "../.bench/remove.nsh"
  Delete /REBOOTOK "$INSTDIR\Uninstall.exe"
  RMDir "$INSTDIR"
  DeleteRegKey HKLM "${REGKEY}"
SectionEnd
