Unicode True
!include "MUI2.nsh"
!include "LogicLib.nsh"
!include "FileFunc.nsh"
!include "Sections.nsh"
!include "x64.nsh"
!include "WinVer.nsh"
!include "build.nsh"
Name "MarketForge Suite ${MF_VERSION}"
OutFile "${MF_OUTPUT}"
InstallDir "$LOCALAPPDATA\Programs\MarketForge\${MF_VERSION}"
RequestExecutionLevel user
SetCompressor /SOLID lzma
BrandingText "MarketForge Suite"
VIProductVersion "${MF_WINDOWS_VERSION}"
VIAddVersionKey "LegalCopyright" "MarketForge contributors"
VIAddVersionKey "ProductName" "MarketForge Suite"
VIAddVersionKey "ProductVersion" "${MF_VERSION}"
VIAddVersionKey "FileVersion" "${MF_VERSION}"
VIAddVersionKey "FileDescription" "MarketForge Suite Setup"
!define MUI_ABORTWARNING
!define MUI_WELCOMEPAGE_TEXT "MarketForge Suite: Simulator, Inference und Python-Werkzeuge.$\r$\n$\r$\nDie Installation erfolgt fuer diesen Benutzer. Vorhandenes Python wird verwendet; eine eigene Python-Laufzeit ist nicht enthalten."
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_COMPONENTS
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "German"
Var PythonOption
Var BootstrapOption
Section "-Preflight"
  Call PreflightPython
SectionEnd
Section "Simulator, Inference und EAs" Native
  SectionIn RO
  SetShellVarContext current
  SetOutPath "$INSTDIR"
  File /r "${MF_PAYLOAD}\*"
  WriteUninstaller "$INSTDIR\Uninstall.exe"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\MarketForge-${MF_VERSION}" "DisplayName" "MarketForge Suite ${MF_VERSION}"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\MarketForge-${MF_VERSION}" "DisplayVersion" "${MF_VERSION}"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\MarketForge-${MF_VERSION}" "UninstallString" '$\"$INSTDIR\Uninstall.exe$\"'
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\MarketForge-${MF_VERSION}" "InstallLocation" "$INSTDIR"
  WriteRegDWORD HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\MarketForge-${MF_VERSION}" "NoModify" 1
  WriteRegDWORD HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\MarketForge-${MF_VERSION}" "NoRepair" 1
  CreateDirectory "$SMPROGRAMS\MarketForge ${MF_VERSION}"
  CreateShortCut "$SMPROGRAMS\MarketForge ${MF_VERSION}\Simulator.lnk" "$INSTDIR\bin\mt5sim-gui.exe"
!ifdef MF_MANAGED_LAYOUT
  CreateShortCut "$SMPROGRAMS\MarketForge ${MF_VERSION}\MarketForge Terminal.lnk" "$INSTDIR\bin\marketforge-terminal.cmd" "" "$SYSDIR\cmd.exe" 0
!else
  CreateShortCut "$SMPROGRAMS\MarketForge ${MF_VERSION}\MarketForge Shell.lnk" "$INSTDIR\bin\marketforge-shell.cmd"
!endif
!ifdef MF_DATA_MANAGER
  CreateShortCut "$SMPROGRAMS\MarketForge ${MF_VERSION}\Data Manager.lnk" "$INSTDIR\bin\mt5-data-manager.cmd" "" "$INSTDIR\share\icons\marketforge-data-manager.ico" 0
!endif
  CreateShortCut "$SMPROGRAMS\MarketForge ${MF_VERSION}\Python einrichten.lnk" "$INSTDIR\bin\marketforge-python-setup.cmd"
  CreateShortCut "$SMPROGRAMS\MarketForge ${MF_VERSION}\Deinstallieren.lnk" "$INSTDIR\Uninstall.exe"
SectionEnd
Section /o "Python bei Bedarf ueber winget installieren" BootstrapPython
SectionEnd
Section /o "Python-Zusatzpakete (Profil full)" PythonFull
SectionEnd
Section "Python-Werkzeuge einrichten (Internet erforderlich)" PythonTools
  StrCpy $BootstrapOption ""
  ${If} ${SectionIsSelected} ${BootstrapPython}
    StrCpy $BootstrapOption "-InstallPython"
  ${EndIf}
  ${If} ${SectionIsSelected} ${PythonFull}
    StrCpy $BootstrapOption "$BootstrapOption -Profile full"
  ${EndIf}
  ExecWait '"$WINDIR\Sysnative\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -ExecutionPolicy Bypass -File "$INSTDIR\python\python.ps1" -Mode Setup -Root "$INSTDIR" $PythonOption $BootstrapOption' $0
  ${If} $0 != 0
    SetErrorLevel 1
    MessageBox MB_OK|MB_ICONSTOP "Python-Einrichtung fehlgeschlagen. Details im Setup-Fenster bzw. unter MarketForge Python-Setup-Protokoll. Native Dateien sind installiert; Python einrichten kann erneut gestartet werden." /SD IDOK
    Abort
  ${EndIf}
SectionEnd
Function PreflightPython
  ${If} ${SectionIsSelected} ${PythonTools}
    InitPluginsDir
    SetOutPath "$PLUGINSDIR\preflight\python"
    File /oname=python.ps1 "${MF_PAYLOAD}\python\python.ps1"
    File /oname=distribution.json "${MF_PAYLOAD}\python\distribution.json"
    StrCpy $BootstrapOption ""
    ${If} ${SectionIsSelected} ${BootstrapPython}
      StrCpy $BootstrapOption "-InstallPython"
    ${EndIf}
    ExecWait '"$WINDIR\Sysnative\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -ExecutionPolicy Bypass -File "$PLUGINSDIR\preflight\python\python.ps1" -Mode Probe -Root "$PLUGINSDIR\preflight" $PythonOption $BootstrapOption' $0
    ${If} $0 != 0
      SetErrorLevel 1
      MessageBox MB_OK|MB_ICONSTOP "Kein unterstuetztes Python verfuegbar. Installieren Sie Python 3.12-3.14 x64 oder aktivieren Sie die optionale Installation ueber winget. Es wurden noch keine MarketForge-Dateien installiert." /SD IDOK
      Abort
    ${EndIf}
  ${EndIf}
FunctionEnd
Function .onInit
  SetRegView 64
  ${IfNot} ${RunningX64}
    MessageBox MB_OK|MB_ICONSTOP "MarketForge benoetigt Windows x64." /SD IDOK
    Abort
  ${EndIf}
  ${IfNot} ${AtLeastWin10}
    MessageBox MB_OK|MB_ICONSTOP "MarketForge benoetigt Windows 10 oder neuer." /SD IDOK
    Abort
  ${EndIf}
  StrCpy $PythonOption ""
  ${GetParameters} $0
!ifdef MF_MANAGED_LAYOUT
  ; Silent native-only installation, independent of Python discovery.
  ClearErrors
  ${GetOptions} $0 "/NOPYTHON" $1
  ${IfNot} ${Errors}
    !insertmacro UnselectSection ${PythonTools}
    !insertmacro UnselectSection ${BootstrapPython}
    !insertmacro UnselectSection ${PythonFull}
  ${EndIf}
!endif
  ${GetOptions} $0 "/PYTHON=" $1
  ${If} $1 != ""
    StrCpy $PythonOption '-Python "$1"'
  ${EndIf}
FunctionEnd
Function un.onInit
  SetRegView 64
FunctionEnd
Section "Uninstall"
  SetShellVarContext current
  !include "uninstall-files.nsh"
  Delete "$INSTDIR\Uninstall.exe"
  RMDir "$INSTDIR"
  Delete "$SMPROGRAMS\MarketForge ${MF_VERSION}\Simulator.lnk"
  Delete "$SMPROGRAMS\MarketForge ${MF_VERSION}\MarketForge Shell.lnk"
  Delete "$SMPROGRAMS\MarketForge ${MF_VERSION}\MarketForge Terminal.lnk"
  Delete "$SMPROGRAMS\MarketForge ${MF_VERSION}\Data Manager.lnk"
  Delete "$SMPROGRAMS\MarketForge ${MF_VERSION}\Python einrichten.lnk"
  Delete "$SMPROGRAMS\MarketForge ${MF_VERSION}\Deinstallieren.lnk"
  RMDir "$SMPROGRAMS\MarketForge ${MF_VERSION}"
  DeleteRegKey HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\MarketForge-${MF_VERSION}"
  ; User environments, models, market data and results are retained.
SectionEnd
