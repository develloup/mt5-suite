Unicode True
!include "LogicLib.nsh"
Name "MarketForge path validation probe"
OutFile "nsis-root-probe.exe"
RequestExecutionLevel user
SilentInstall silent
Var UserDataRoot
Var DiagnosticFile
!include "installer-preflight.nsh"
Section
  ReadEnvStr $INSTDIR "MF_TEST_PROGRAM_ROOT"
  ReadEnvStr $UserDataRoot "MF_TEST_DATA_ROOT"
  ReadEnvStr $DiagnosticFile "MF_TEST_DIAGNOSTIC"
  Push "preflight: program=$INSTDIR data=$UserDataRoot"
  Call InstallDiagnostic
  Call ValidateDataRoot
  Push "validated: program=$INSTDIR data=$UserDataRoot"
  Call InstallDiagnostic
  SetErrorLevel 0
SectionEnd
