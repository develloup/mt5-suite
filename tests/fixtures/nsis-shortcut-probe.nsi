Unicode True
Name "MarketForge shortcut probe"
OutFile "nsis-shortcut-probe.exe"
RequestExecutionLevel user
SilentInstall silent
Section
  SetOutPath "$EXEDIR\installed\bin"
  CreateShortCut "$EXEDIR\Simulator.lnk" "$OUTDIR\mt5sim-gui.exe"
  CreateShortCut "$EXEDIR\Terminal.lnk" "$OUTDIR\marketforge-terminal.cmd" "" "$SYSDIR\cmd.exe" 0
  CreateShortCut "$EXEDIR\Data Manager.lnk" "$OUTDIR\marketforge-data-manager-gui.exe" "" "$EXEDIR\installed\share\icons\marketforge-data-manager.ico" 0
SectionEnd
