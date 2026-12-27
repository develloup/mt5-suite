Unicode True
!include "LogicLib.nsh"
Name "MarketForge registry enumeration probe"
OutFile "nsis-registry-probe.exe"
RequestExecutionLevel user
SilentInstall silent
Var UserDataRoot
Var DiagnosticFile
Var ProbeKey
Var ProbeIndex
Var ProbeName
!include "installer-preflight.nsh"
Section
  ReadEnvStr $ProbeKey "MF_TEST_REGISTRY_KEY"
  ReadEnvStr $DiagnosticFile "MF_TEST_DIAGNOSTIC"
  StrCpy $ProbeIndex 0
  ${Do}
    ClearErrors
    EnumRegKey $ProbeName HKCU "$ProbeKey" $ProbeIndex
    ${If} ${Errors}
      SetErrorLevel 1
      Quit
    ${EndIf}
    !insertmacro MarketForgeStopAtRegistryEnd $ProbeName
    Push "$ProbeName"
    Call InstallDiagnostic
    IntOp $ProbeIndex $ProbeIndex + 1
  ${Loop}
  Push "completed: $ProbeIndex"
  Call InstallDiagnostic
  SetErrorLevel 0
SectionEnd
