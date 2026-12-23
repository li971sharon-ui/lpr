Unicode true
!include "x64.nsh"
!include "WinVer.nsh"
!include "MUI2.nsh"
!define PW_EDITION "Platewise User Edition"
!define PW_BASENAME "Platewise-User-Setup"
!include "version.nsh"
RequestExecutionLevel user
InstallDir "$LOCALAPPDATA\Programs\PlatewiseUser"
SetCompressor zlib
CRCCheck force
ShowInstDetails show
!define REGKEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\PlatewiseUser"
!define MUI_WELCOMEPAGE_TEXT "Install Platewise offline for your Windows account. Setup checks the local runtime, model files and sample detection. Close Platewise first. Setup can update an existing User Edition and keeps your jobs."
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "English"
!macro Fail msg
  MessageBox MB_OK|MB_ICONSTOP "${msg}" /SD IDOK
  SetErrorLevel 1
  Abort
!macroend
Function .onInit
  SetShellVarContext current
  SetRegView 64
  StrCpy $INSTDIR "$LOCALAPPDATA\Programs\PlatewiseUser"
  ${IfNot} ${AtLeastWin10}
    !insertmacro Fail "Windows 10 or newer is required."
  ${EndIf}
  ${IfNot} ${IsNativeAMD64}
    !insertmacro Fail "This installer requires x64 Windows."
  ${EndIf}
  StrLen $0 $INSTDIR
  ${If} $0 > 134
    !insertmacro Fail "The local profile path is too long for this package."
  ${EndIf}
  System::Call 'kernel32::GetDiskFreeSpaceExW(w "$LOCALAPPDATA", *l .r1, p 0, p 0)i.r0'
  ${If} $0 == 0
    !insertmacro Fail "Cannot check available space under Local AppData."
  ${EndIf}
  System::Int64Op $1 < 1073741824
  Pop $0
  ${If} $0 != 0
    !insertmacro Fail "Free at least 1 GiB on your profile drive before setup."
  ${EndIf}
FunctionEnd
Var Target
Var Backup
Var Stage
Var Existing
Var OldUninstaller
Section
  DetailPrint "Checking access to your local profile..."
  System::Call 'kernel32::CreateMutexW(p 0, i 0, w "Local\PlatewiseUserApp_v1")p.r0 ?e'
  Pop $1
  ${If} $0 == 0
  ${OrIf} $1 == 183
    !insertmacro Fail "Close Platewise with Ctrl+C and close any other setup or removal window before updating."
  ${EndIf}
  StrCpy $Target "$INSTDIR"
  StrCpy $Existing 0
  StrCpy $OldUninstaller 0
  ClearErrors
  CreateDirectory "$LOCALAPPDATA\Programs"
  IfErrors 0 inspect
  !insertmacro Fail "Cannot create or open $LOCALAPPDATA\Programs. Ask IT to check folder access."
inspect:
  System::Call 'kernel32::GetFileAttributesW(w "$Target")i.r0 ?e'
  Pop $2
  ${If} $0 == -1
    ${If} $2 != 2
      !insertmacro Fail "Cannot inspect $Target (Windows error $2). Ask IT to check folder access."
    ${EndIf}
  ${Else}
    IntOp $3 $0 & 0x410
    ${If} $3 != 16
      !insertmacro Fail "Expected an ordinary folder at $Target. Setup will not replace a file or redirected folder."
    ${EndIf}
    StrCpy $Existing 1
  ${EndIf}
  System::Call 'kernel32::GetCurrentProcessId()i.r0'
  StrCpy $Stage "$LOCALAPPDATA\Programs\PWNew$0"
  StrCpy $Backup "$LOCALAPPDATA\Programs\PWOld$0"
  ${If} $Existing == 1
    IfFileExists "$Target\user_windows.py" known unknown
known:
    IfFileExists "$Target\files.sha256" upgrade unknown
unknown:
    MessageBox MB_YESNO|MB_DEFBUTTON2|MB_ICONQUESTION "A folder already exists at $Target. It may be an incomplete installation. Preserve it as $Backup and install Platewise in its place?" /SD IDNO IDYES stage_new
    !insertmacro Fail "Existing folder left unchanged."
upgrade:
    MessageBox MB_YESNO|MB_ICONQUESTION "Update the existing Platewise User Edition? Your jobs stay in place. Setup will keep the previous program files in $Backup." /SD IDYES IDYES stage_new
    !insertmacro Fail "Update cancelled. Existing installation left unchanged."
  ${EndIf}
stage_new:
  System::Call 'kernel32::CreateDirectoryW(w "$Stage", p 0)i.r0 ?e'
  Pop $2
  ${If} $0 == 0
    !insertmacro Fail "Cannot create $Stage (Windows error $2). Your previous installation is unchanged. Check folder permissions or retry setup."
  ${EndIf}
  StrCpy $INSTDIR "$Stage"
  ClearErrors
  SetOutPath "$INSTDIR"
  IfErrors 0 unpack
  !insertmacro Fail "Cannot open $Stage for writing. Existing program files are unchanged."
unpack:
  File /r "../.bench/windows-user/*"
  DetailPrint "Verifying libraries, storage, port 8765, file hashes and plate detection..."
  nsExec::ExecToLog '"$INSTDIR\.venv\python.exe" -X utf8 -B "$INSTDIR\user_windows.py" --check'
  Pop $0
  StrCmp $0 "0" register
  StrCpy $1 "Prerequisite check failed ($0). See setup details and $LOCALAPPDATA\Platewise\setup-check.log if created."
  Goto rollback
register:
  ClearErrors
  WriteUninstaller "$INSTDIR\Uninstall.exe"
  IfErrors 0 register_user
  StrCpy $1 "Cannot write the uninstaller in $INSTDIR."
  Goto rollback
register_user:
  ; Keep the working directory outside both trees while moving them.
  SetOutPath "$LOCALAPPDATA"
  ${If} $Existing == 1
    System::Call 'kernel32::MoveFileW(w "$Target", w "$Backup")i.r0 ?e'
    Pop $2
    ${If} $0 == 0
      StrCpy $1 "Cannot move the previous application folder (Windows error $2). Close Platewise and any open files in $Target, then retry."
      Goto rollback
    ${EndIf}
    ; The earlier uninstaller targets a fixed path. Never leave it active in a backup.
    IfFileExists "$Backup\Uninstall.exe" 0 activate
    ClearErrors
    Rename "$Backup\Uninstall.exe" "$Backup\Uninstall.exe.saved"
    IfErrors 0 disabled
    StrCpy $1 "Could not secure the old uninstaller. Close any open removal window."
    Goto restore
disabled:
    StrCpy $OldUninstaller 1
  ${EndIf}
activate:
  System::Call 'kernel32::MoveFileW(w "$Stage", w "$Target")i.r0 ?e'
  Pop $2
  ${If} $0 == 0
    StrCpy $1 "Could not activate the checked installation (Windows error $2)."
    Goto restore
  ${EndIf}
  StrCpy $INSTDIR "$Target"
  SetOutPath "$INSTDIR"
  ClearErrors
  WriteRegStr HKCU "${REGKEY}" "DisplayName" "Platewise User Edition (x64)"
  WriteRegStr HKCU "${REGKEY}" "DisplayVersion" "${PW_VERSION}"
  WriteRegStr HKCU "${REGKEY}" "InstallLocation" "$INSTDIR"
  WriteRegStr HKCU "${REGKEY}" "UninstallString" '"$INSTDIR\Uninstall.exe"'
  WriteRegStr HKCU "${REGKEY}" "QuietUninstallString" '"$INSTDIR\Uninstall.exe" /S'
  WriteRegDWORD HKCU "${REGKEY}" "NoModify" 1
  WriteRegDWORD HKCU "${REGKEY}" "NoRepair" 1
  IfErrors 0 shortcuts
  StrCpy $1 "Windows could not register the uninstaller for your account under HKCU\${REGKEY}."
  SetOutPath "$LOCALAPPDATA"
  ClearErrors
  Rename "$Target" "$Stage"
  IfErrors 0 reg_restore
  !insertmacro Fail "Cannot undo a registration error. The verified program is at $Target. Check $Backup for any previous installation."
reg_restore:
  StrCpy $INSTDIR "$Stage"
  ${If} $Existing == 0
    DeleteRegKey HKCU "${REGKEY}"
  ${EndIf}
  Goto restore
shortcuts:
  StrCpy $3 ""
  ClearErrors
  CreateShortcut "$SMPROGRAMS\Platewise User.lnk" "$INSTDIR\Launch.cmd" "" "$INSTDIR\static\platewise.ico"
  CreateShortcut "$SMPROGRAMS\Platewise Check.lnk" "$INSTDIR\Check.cmd"
  IfErrors 0 desktop
  StrCpy $3 "Start menu "
desktop:
  ClearErrors
  CreateShortcut "$DESKTOP\Platewise User.lnk" "$INSTDIR\Launch.cmd" "" "$INSTDIR\static\platewise.ico"
  IfErrors 0 check_shortcuts
  StrCpy $3 "$3Desktop "
check_shortcuts:
  StrCmp $3 "" done
  DetailPrint "Optional shortcuts unavailable in $3"
  MessageBox MB_OK|MB_ICONINFORMATION "Platewise installed. Some shortcuts could not be created ($3). To open Platewise, use $INSTDIR\Launch.cmd." /SD IDOK
  Goto done
restore:
  ${If} $Existing == 1
    ${If} $OldUninstaller == 1
      ClearErrors
      Rename "$Backup\Uninstall.exe.saved" "$Backup\Uninstall.exe"
      IfErrors 0 restore_dir
      !insertmacro Fail "Could not restore the old uninstaller. Previous files remain at $Backup. Ask IT for assistance."
    ${EndIf}
restore_dir:
    ClearErrors
    Rename "$Backup" "$Target"
    IfErrors 0 rollback
    !insertmacro Fail "Cannot restore the previous program folder. Previous files remain at $Backup. Ask IT for assistance."
  ${EndIf}
rollback:
  SetOutPath "$TEMP"
  StrCpy $INSTDIR "$Stage"
  Delete "$INSTDIR\Uninstall.exe"
  !include "../.bench/user-remove.nsh"
  RMDir "$INSTDIR"
  !insertmacro Fail "$1"
done:
SectionEnd
Function un.onInit
  SetShellVarContext current
  SetRegView 64
  StrCpy $INSTDIR "$LOCALAPPDATA\Programs\PlatewiseUser"
  System::Call 'kernel32::CreateMutexW(p 0, i 0, w "Local\PlatewiseUserApp_v1")p.r0 ?e'
  Pop $1
  ${If} $0 == 0
  ${OrIf} $1 == 183
    !insertmacro Fail "Close Platewise with Ctrl+C before uninstalling."
  ${EndIf}
FunctionEnd
Section "Uninstall"
  SetOutPath "$TEMP"
  !include "../.bench/user-remove.nsh"
  Delete "$DESKTOP\Platewise User.lnk"
  Delete "$SMPROGRAMS\Platewise User.lnk"
  Delete "$SMPROGRAMS\Platewise Check.lnk"
  Delete "$INSTDIR\Uninstall.exe"
  DeleteRegKey HKCU "${REGKEY}"
  RMDir "$INSTDIR"
  DetailPrint "Your Platewise data is retained in Local AppData."
SectionEnd
