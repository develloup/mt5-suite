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
Var UserDataRoot
Var CommandParameters
Var DiagnosticFile
!define MUI_ABORTWARNING
!define MUI_WELCOMEPAGE_TEXT "MarketForge Suite: Simulator, Inference und Python-Werkzeuge.$\r$\n$\r$\nDie Installation erfolgt fuer diesen Benutzer. Vorhandenes Python wird verwendet; eine eigene Python-Laufzeit ist nicht enthalten."
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_COMPONENTS
!insertmacro MUI_PAGE_DIRECTORY
!define MUI_DIRECTORYPAGE_VARIABLE $UserDataRoot
!define MUI_PAGE_HEADER_TEXT "MarketForge Datenverzeichnis"
!define MUI_PAGE_HEADER_SUBTEXT "Marktdaten, Module und Ergebnisse getrennt von Programmen speichern."
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "German"
Var PythonOption
Var BootstrapOption
Var OldIndex
Var OldKey
Var OldRoot
Var OldVersion
Var OldExit
Var RemoveOldFailed
Section "-Preflight"
  Push "preflight: program=$INSTDIR data=$UserDataRoot"
  Call InstallDiagnostic
  Call ValidateDataRoot
  Push "data root validated"
  Call InstallDiagnostic
  Call PreflightPython
  Push "Python preflight completed"
  Call InstallDiagnostic
SectionEnd
Section "Simulator, Inference und SDK" Native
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
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\MarketForge-${MF_VERSION}" "DataRoot" "$UserDataRoot"
  ; Initialize user data even for native-only installation.
  StrCpy $0 $UserDataRoot
  CreateDirectory "$0\Config"
  CreateDirectory "$0\Dukascopy"
  CreateDirectory "$0\HistData"
  CreateDirectory "$0\MarketData"
  CreateDirectory "$0\Experts"
  CreateDirectory "$0\Indicators"
  CreateDirectory "$0\Inferences"
  CreateDirectory "$0\Libraries"
  CreateDirectory "$0\Models"
  CreateDirectory "$0\Orchestrations"
  CreateDirectory "$0\Files"
  CreateDirectory "$0\History"
  CreateDirectory "$0\Logs"
  CreateDirectory "$0\Reports"
  CreateDirectory "$0\Output"
  CreateDirectory "$0\Benchmark"
  CreateDirectory "$0\Runtime"
  CreateDirectory "$0\Logs\Installer"
  CreateDirectory "$0\Logs\Simulator"
  CreateDirectory "$0\Logs\DataManager"
  CreateDirectory "$0\Logs\Download"
  CreateDirectory "$0\Logs\Conversion"
  CreateDirectory "$0\Logs\Pipeline"
  CreateDirectory "$0\Logs\Research"
  CreateDirectory "$0\Logs\Orchestrator"
  CreateDirectory "$0\Logs\Inference"
  CreateDirectory "$0\Reports\Backtests"
  CreateDirectory "$0\Reports\MarketData"
  CreateDirectory "$0\Reports\Research"
  CreateDirectory "$0\Reports\Training"
  CreateDirectory "$0\Reports\Orchestrations"
  CreateDirectory "$0\Output\Backtests"
  CreateDirectory "$0\Output\Datasets"
  CreateDirectory "$0\Output\Features"
  CreateDirectory "$0\Output\Predictions"
  CreateDirectory "$0\Output\Signals"
SectionEnd
!ifdef MF_EXAMPLE_DATA
SectionGroup "Examples" ExampleGroup
Section "Expert Advisors" ExampleExperts
  SetOutPath "$UserDataRoot\Experts"
  SetOverwrite off
  File /r "${MF_EXAMPLE_DATA}\Experts\*"
  SetOverwrite on
SectionEnd
Section "Indicators" ExampleIndicators
  SetOutPath "$UserDataRoot\Indicators"
  SetOverwrite off
  File /r "${MF_EXAMPLE_DATA}\Indicators\*"
  SetOverwrite on
SectionEnd
Section "Inferences" ExampleInferences
  SetOutPath "$UserDataRoot\Inferences"
  SetOverwrite off
  File /r "${MF_EXAMPLE_DATA}\Inferences\*"
  SetOverwrite on
SectionEnd
SectionGroupEnd
!endif
SectionGroup "Startmenue" StartMenu
Section "Simulator" MenuSimulator
  SetShellVarContext current
  SetOutPath "$INSTDIR\bin"
  CreateDirectory "$SMPROGRAMS\MarketForge ${MF_VERSION}"
!ifdef MF_MANAGED_LAYOUT
  CreateShortCut "$SMPROGRAMS\MarketForge ${MF_VERSION}\Simulator.lnk" "$INSTDIR\bin\marketforge-simulator.cmd" "" "$INSTDIR\bin\mt5sim-gui.exe" 0
!else
  CreateShortCut "$SMPROGRAMS\MarketForge ${MF_VERSION}\Simulator.lnk" "$INSTDIR\bin\mt5sim-gui.exe"
!endif
SectionEnd
Section "MarketForge Terminal" MenuTerminal
  SetShellVarContext current
  SetOutPath "$INSTDIR\bin"
  CreateDirectory "$SMPROGRAMS\MarketForge ${MF_VERSION}"
!ifdef MF_MANAGED_LAYOUT
  CreateShortCut "$SMPROGRAMS\MarketForge ${MF_VERSION}\MarketForge Terminal.lnk" "$INSTDIR\bin\marketforge-terminal.cmd" "" "$SYSDIR\cmd.exe" 0
!else
  CreateShortCut "$SMPROGRAMS\MarketForge ${MF_VERSION}\MarketForge Shell.lnk" "$INSTDIR\bin\marketforge-shell.cmd"
!endif
SectionEnd
!ifdef MF_DATA_MANAGER
Section "Data Manager" MenuDataManager
  SetShellVarContext current
  SetOutPath "$INSTDIR\bin"
  CreateDirectory "$SMPROGRAMS\MarketForge ${MF_VERSION}"
  CreateShortCut "$SMPROGRAMS\MarketForge ${MF_VERSION}\Data Manager.lnk" "$INSTDIR\bin\mt5-data-manager.cmd" "" "$INSTDIR\share\icons\marketforge-data-manager.ico" 0
SectionEnd
!endif
!ifdef MF_SDK
Section "MarketForge Developer Terminal" MenuDeveloper
  SetShellVarContext current
  SetOutPath "$INSTDIR\bin"
  CreateDirectory "$SMPROGRAMS\MarketForge ${MF_VERSION}"
  CreateShortCut "$SMPROGRAMS\MarketForge ${MF_VERSION}\MarketForge Developer Terminal.lnk" "$INSTDIR\bin\marketforge-developer-terminal.cmd" "" "$SYSDIR\cmd.exe" 0
SectionEnd
Section "SDK und Dokumentation" MenuSDK
  SetShellVarContext current
  SetOutPath "$INSTDIR\sdk"
  CreateDirectory "$SMPROGRAMS\MarketForge ${MF_VERSION}"
  CreateShortCut "$SMPROGRAMS\MarketForge ${MF_VERSION}\SDK.lnk" "$INSTDIR\sdk"
  CreateShortCut "$SMPROGRAMS\MarketForge ${MF_VERSION}\SDK Dokumentation.lnk" "$INSTDIR\sdk\README.md"
SectionEnd
!endif
Section "Python Setup und Verzeichnisse" MenuTools
  SetShellVarContext current
  SetOutPath "$INSTDIR"
  CreateDirectory "$SMPROGRAMS\MarketForge ${MF_VERSION}"
  CreateShortCut "$SMPROGRAMS\MarketForge ${MF_VERSION}\Python einrichten.lnk" "$INSTDIR\bin\marketforge-python-setup.cmd"
  CreateShortCut "$SMPROGRAMS\MarketForge ${MF_VERSION}\Deinstallieren.lnk" "$INSTDIR\Uninstall.exe"
  CreateShortCut "$SMPROGRAMS\MarketForge ${MF_VERSION}\Installation.lnk" "$INSTDIR"
  CreateShortCut "$SMPROGRAMS\MarketForge ${MF_VERSION}\Daten.lnk" "$UserDataRoot"
SectionEnd
SectionGroupEnd
SectionGroup "Desktop" DesktopGroup
!ifdef MF_SDK
Section "MarketForge Developer Terminal" DesktopDeveloper
  SetShellVarContext current
  SetOutPath "$INSTDIR\bin"
  CreateShortCut "$DESKTOP\MarketForge ${MF_VERSION} Developer Terminal.lnk" "$INSTDIR\bin\marketforge-developer-terminal.cmd" "" "$SYSDIR\cmd.exe" 0
SectionEnd
!endif
Section "Simulator" DesktopSimulator
  SetShellVarContext current
  SetOutPath "$INSTDIR\bin"
!ifdef MF_MANAGED_LAYOUT
  CreateShortCut "$DESKTOP\MarketForge ${MF_VERSION} Simulator.lnk" "$INSTDIR\bin\marketforge-simulator.cmd" "" "$INSTDIR\bin\mt5sim-gui.exe" 0
!else
  CreateShortCut "$DESKTOP\MarketForge ${MF_VERSION} Simulator.lnk" "$INSTDIR\bin\mt5sim-gui.exe"
!endif
SectionEnd
!ifdef MF_MANAGED_LAYOUT
Section "MarketForge Terminal" DesktopTerminal
  SetShellVarContext current
  SetOutPath "$INSTDIR\bin"
  CreateShortCut "$DESKTOP\MarketForge ${MF_VERSION} Terminal.lnk" "$INSTDIR\bin\marketforge-terminal.cmd" "" "$SYSDIR\cmd.exe" 0
SectionEnd
!endif
!ifdef MF_DATA_MANAGER
Section "Data Manager" DesktopDataManager
  SetShellVarContext current
  SetOutPath "$INSTDIR\bin"
  CreateShortCut "$DESKTOP\MarketForge ${MF_VERSION} Data Manager.lnk" "$INSTDIR\bin\mt5-data-manager.cmd" "" "$INSTDIR\share\icons\marketforge-data-manager.ico" 0
SectionEnd
!endif
SectionGroupEnd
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
  ExecWait '"$WINDIR\Sysnative\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -ExecutionPolicy Bypass -File "$INSTDIR\python\python.ps1" -Mode Setup -Root "$INSTDIR" -DataRoot "$UserDataRoot" $PythonOption $BootstrapOption' $0
  ${If} $0 != 0
    SetErrorLevel 1
    MessageBox MB_OK|MB_ICONSTOP "Python-Einrichtung fehlgeschlagen. Details im Setup-Fenster bzw. unter MarketForge Python-Setup-Protokoll. Native Dateien sind installiert; Python einrichten kann erneut gestartet werden." /SD IDOK
    Abort
  ${EndIf}
SectionEnd
Section /o "Andere installierte MarketForge-Versionen entfernen" RemoveOld
  ; Run only after all selected installation/setup sections have succeeded.
  ; Enumerate per-user registrations, never arbitrary directories.
  StrCpy $OldIndex 0
  StrCpy $RemoveOldFailed 0
  ${Do}
    ClearErrors
    EnumRegKey $OldKey HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall" $OldIndex
    ${If} ${Errors}
      ${ExitDo}
    ${EndIf}
    IntOp $OldIndex $OldIndex + 1
    StrCpy $0 $OldKey 12
    ${If} $0 != "MarketForge-"
      ${Continue}
    ${EndIf}
    ${If} $OldKey == "MarketForge-${MF_VERSION}"
      ${Continue}
    ${EndIf}
    ReadRegStr $OldVersion HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\$OldKey" "DisplayVersion"
    ReadRegStr $OldRoot HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\$OldKey" "InstallLocation"
    ReadRegStr $0 HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\$OldKey" "UninstallString"
    ${If} $OldVersion == ""
    ${OrIf} $OldKey != "MarketForge-$OldVersion"
    ${OrIf} $OldRoot == ""
    ${OrIf} $0 != '$\"$OldRoot\Uninstall.exe$\"'
      DetailPrint "Ueberspringe ungueltige Registrierung: $OldKey"
      StrCpy $RemoveOldFailed 1
      ${Continue}
    ${EndIf}
    GetFullPathName $OldRoot "$OldRoot"
    GetFullPathName $0 "$INSTDIR"
    ${If} $OldRoot == $0
      StrCpy $RemoveOldFailed 1
      ${Continue}
    ${EndIf}
    ${IfNot} ${FileExists} "$OldRoot\suite.lock.json"
    ${OrIfNot} ${FileExists} "$OldRoot\Uninstall.exe"
      StrCpy $RemoveOldFailed 1
      ${Continue}
    ${EndIf}
    DetailPrint "Entferne MarketForge $OldVersion: $OldRoot"
    ; _?= runs the registered NSIS uninstaller synchronously in place.
    SetOutPath "$INSTDIR"
    ClearErrors
    ExecWait '"$OldRoot\Uninstall.exe" /S _?=$OldRoot' $OldExit
    ${If} ${Errors}
    ${OrIf} $OldExit != 0
      StrCpy $RemoveOldFailed 1
      ${Continue}
    ${EndIf}
    ClearErrors
    ReadRegStr $0 HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\$OldKey" "DisplayVersion"
    ${IfNot} ${Errors}
      StrCpy $RemoveOldFailed 1
      ${Continue}
    ${EndIf}
    Delete "$OldRoot\Uninstall.exe"
    RMDir "$OldRoot"
    ; Deleting a registry key shifts enumeration indices.
    StrCpy $OldIndex 0
  ${Loop}
  ${If} $RemoveOldFailed == 1
    DetailPrint "Nicht alle alten Versionen konnten entfernt werden. Neue Installation bleibt erhalten."
    MessageBox MB_OK|MB_ICONEXCLAMATION "Nicht alle alten Versionen konnten entfernt werden. Die neue Installation bleibt erhalten." /SD IDOK
    SetErrorLevel 1
  ${EndIf}
SectionEnd

Function InstallDiagnostic
  Exch $9
  Push $8
  ${If} $DiagnosticFile != ""
    ClearErrors
    FileOpen $8 "$DiagnosticFile" a
    ${IfNot} ${Errors}
      FileWrite $8 "$9$\r$\n"
      FileClose $8
    ${EndIf}
  ${EndIf}
  Pop $8
  Pop $9
FunctionEnd
Function ValidateDataRoot
  ; Reject equal or nested roots in either direction before writing files.
  GetFullPathName $UserDataRoot "$UserDataRoot"
  GetFullPathName $INSTDIR "$INSTDIR"
  StrCpy $0 $UserDataRoot
  ${Do}
    ${If} $0 == $INSTDIR
      Goto invalid_data_root
    ${EndIf}
    ${GetParent} "$0" $1
    ${If} $1 == $0
    ${OrIf} $1 == ""
      ${ExitDo}
    ${EndIf}
    StrCpy $0 $1
  ${Loop}
  StrCpy $0 $INSTDIR
  ${Do}
    ${If} $0 == $UserDataRoot
      Goto invalid_data_root
    ${EndIf}
    ${GetParent} "$0" $1
    ${If} $1 == $0
    ${OrIf} $1 == ""
      ${ExitDo}
    ${EndIf}
    StrCpy $0 $1
  ${Loop}
  Return
  invalid_data_root:
    Push "invalid data root: program=$INSTDIR data=$UserDataRoot"
    Call InstallDiagnostic
    SetErrorLevel 1
    MessageBox MB_OK|MB_ICONSTOP "Programm- und Datenverzeichnis muessen getrennt sein." /SD IDOK
    Abort
FunctionEnd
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
      Push "Python probe failed: exit=$0"
      Call InstallDiagnostic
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
  ReadEnvStr $DiagnosticFile "MARKETFORGE_INSTALL_DIAGNOSTIC"
  ReadEnvStr $1 "LOCALAPPDATA"
  ${If} $1 == ""
    StrCpy $1 "$LOCALAPPDATA"
  ${EndIf}
  StrCpy $UserDataRoot "$1\MarketForge"
  ReadRegStr $1 HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\MarketForge-${MF_VERSION}" "DataRoot"
  ${If} $1 != ""
    StrCpy $UserDataRoot $1
  ${EndIf}
  ReadEnvStr $1 "MARKETFORGE_HOME"
  ${If} $1 != ""
    StrCpy $UserDataRoot $1
  ${EndIf}
  StrCpy $PythonOption ""
  ${GetParameters} $CommandParameters
  ClearErrors
  ${GetOptions} $CommandParameters "/DATAROOT=" $1
  ${IfNot} ${Errors}
    StrCpy $UserDataRoot $1
  ${EndIf}
!ifdef MF_EXAMPLE_DATA
  ; Exclusions are independent and also set the initial interactive selection.
  ClearErrors
  ${GetOptions} $CommandParameters "/NOEXAMPLES" $1
  ${IfNot} ${Errors}
    !insertmacro UnselectSection ${ExampleExperts}
    !insertmacro UnselectSection ${ExampleIndicators}
    !insertmacro UnselectSection ${ExampleInferences}
  ${EndIf}
  ClearErrors
  ${GetOptions} $CommandParameters "/NOEXPERTS" $1
  ${IfNot} ${Errors}
    !insertmacro UnselectSection ${ExampleExperts}
  ${EndIf}
  ClearErrors
  ${GetOptions} $CommandParameters "/NOINDICATORS" $1
  ${IfNot} ${Errors}
    !insertmacro UnselectSection ${ExampleIndicators}
  ${EndIf}
  ClearErrors
  ${GetOptions} $CommandParameters "/NOINFERENCES" $1
  ${IfNot} ${Errors}
    !insertmacro UnselectSection ${ExampleInferences}
  ${EndIf}
!endif
  ; Silent installs preserve existing versions unless explicitly requested.
  ClearErrors
  ${GetOptions} $CommandParameters "/REMOVEOLD" $1
  ${IfNot} ${Errors}
    !insertmacro SelectSection ${RemoveOld}
  ${EndIf}
!ifdef MF_MANAGED_LAYOUT
  ; Silent native-only installation, independent of Python discovery.
  ClearErrors
  ${GetOptions} $CommandParameters "/NOPYTHON" $1
  ${IfNot} ${Errors}
    !insertmacro UnselectSection ${PythonTools}
    !insertmacro UnselectSection ${BootstrapPython}
    !insertmacro UnselectSection ${PythonFull}
  ${EndIf}
!endif
  ${GetOptions} $CommandParameters "/PYTHON=" $1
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
  Delete "$SMPROGRAMS\MarketForge ${MF_VERSION}\Installation.lnk"
  Delete "$SMPROGRAMS\MarketForge ${MF_VERSION}\Daten.lnk"
  Delete "$DESKTOP\MarketForge ${MF_VERSION} Simulator.lnk"
  Delete "$DESKTOP\MarketForge ${MF_VERSION} Terminal.lnk"
  Delete "$DESKTOP\MarketForge ${MF_VERSION} Data Manager.lnk"
  Delete "$SMPROGRAMS\MarketForge ${MF_VERSION}\MarketForge Developer Terminal.lnk"
  Delete "$SMPROGRAMS\MarketForge ${MF_VERSION}\SDK.lnk"
  Delete "$SMPROGRAMS\MarketForge ${MF_VERSION}\SDK Dokumentation.lnk"
  Delete "$DESKTOP\MarketForge ${MF_VERSION} Developer Terminal.lnk"
  RMDir "$SMPROGRAMS\MarketForge ${MF_VERSION}"
  DeleteRegKey HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\MarketForge-${MF_VERSION}"
  ; User environments, models, market data and results are retained.
SectionEnd
