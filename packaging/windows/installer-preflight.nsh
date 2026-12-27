; Shared by the actual installer and the executable Windows preflight probe.
; Requires LogicLib.nsh and the UserDataRoot / DiagnosticFile variables.
Function InstallDiagnostic
  Exch $9
  Push $8
  ${If} $DiagnosticFile != ""
    ClearErrors
    FileOpen $8 "$DiagnosticFile" a
    ${IfNot} ${Errors}
      ; Append mode preserves contents but does not seek to EOF.
      FileSeek $8 0 END
      FileWriteUTF16LE $8 "$9$\r$\n"
      FileClose $8
    ${EndIf}
  ${EndIf}
  Pop $8
  Pop $9
FunctionEnd

Function NormalizeInstallRoot
  ; NSIS GetFullPathName uses filesystem lookup and can return an empty
  ; string for a new directory. Win32 GetFullPathNameW is lexical: neither
  ; the directory nor its parents need to exist. Return an empty string on
  ; failure; never silently accept an empty or truncated path.
  Exch $0
  Push $1
  Push $2
  StrCpy $1 ""
  ${If} $0 != ""
    ClearErrors
    System::Call 'kernel32::GetFullPathNameW(w r0, i ${NSIS_MAX_STRLEN}, w .r1, p 0) i .r2'
    ${If} ${Errors}
    ${OrIf} $2 == 0
    ${OrIf} $2 >= ${NSIS_MAX_STRLEN}
      StrCpy $1 ""
    ${EndIf}
    ; Leave room for the comparison separator and terminating NUL.
    StrLen $2 $1
    IntOp $2 $2 + 1
    ${If} $2 >= ${NSIS_MAX_STRLEN}
      StrCpy $1 ""
    ${EndIf}
  ${EndIf}
  StrCpy $0 $1
  Pop $2
  Pop $1
  Exch $0
FunctionEnd

Function ValidateDataRoot
  ; Keep the original paths until both normalization and separation succeed.
  ; Validation must not create either root or depend on their existence.
  Push "$INSTDIR"
  Call NormalizeInstallRoot
  Pop $3
  Push "$UserDataRoot"
  Call NormalizeInstallRoot
  Pop $4
  ${If} $3 == ""
  ${OrIf} $4 == ""
    Push "path normalization failed: program=$INSTDIR data=$UserDataRoot"
    Call InstallDiagnostic
    Goto invalid_data_root
  ${EndIf}

  ; Compare complete path components, case-insensitively (LogicLib StrCmp).
  ; A trailing separator makes equality and both nesting directions the same
  ; prefix check, without rejecting sibling names such as Data and Data2.
  StrCpy $0 $3
  StrCpy $1 $4
  StrCpy $2 $0 1 -1
  ${If} $2 != "\"
    StrCpy $0 "$0\"
  ${EndIf}
  StrCpy $2 $1 1 -1
  ${If} $2 != "\"
    StrCpy $1 "$1\"
  ${EndIf}
  StrLen $2 $0
  StrCpy $5 $1 $2
  ${If} $5 == $0
    Goto invalid_data_root
  ${EndIf}
  StrLen $2 $1
  StrCpy $5 $0 $2
  ${If} $5 == $1
    Goto invalid_data_root
  ${EndIf}
  StrCpy $INSTDIR $3
  StrCpy $UserDataRoot $4
  Return

  invalid_data_root:
    Push "invalid data root: program=$INSTDIR data=$UserDataRoot"
    Call InstallDiagnostic
    SetErrorLevel 1
    MessageBox MB_OK|MB_ICONSTOP "Programm- und Datenverzeichnis muessen getrennt sein." /SD IDOK
    Abort
FunctionEnd

; Shared termination contract for registry enumeration and the executable probe.
; An empty key name is normal EOF, regardless of the error flag.
!macro MarketForgeStopAtRegistryEnd Key
  ${If} ${Key} == ""
    ${ExitDo}
  ${EndIf}
!macroend
