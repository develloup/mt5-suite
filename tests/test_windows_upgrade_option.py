"""Static installer contract; real NSIS execution is qualified on Windows."""
from pathlib import Path
import unittest

SCRIPT = (Path(__file__).resolve().parents[1] / 'packaging/windows/installer.nsi').read_text()


class WindowsUpgradeOptionTests(unittest.TestCase):
    def test_removal_is_opt_in_and_runs_after_setup(self):
        start = SCRIPT.index('Section /o "Andere installierte MarketForge-Versionen entfernen" RemoveOld')
        self.assertGreater(start, SCRIPT.index('Section "Python-Werkzeuge einrichten'))
        self.assertIn('${GetOptions} $0 "/REMOVEOLD" $1', SCRIPT)
        self.assertIn('!insertmacro SelectSection ${RemoveOld}', SCRIPT)

    def test_removal_uses_registered_uninstaller_not_recursive_deletion(self):
        section = SCRIPT.split('RemoveOld\n', 1)[1].split('SectionEnd', 1)[0]
        for required in ('EnumRegKey', 'InstallLocation', 'UninstallString',
                         'MarketForge-${MF_VERSION}', 'suite.lock.json',
                         'ExecWait', '/S _?=$OldRoot', '$OldExit != 0',
                         'StrCpy $OldIndex 0', 'SetErrorLevel 1'):
            self.assertIn(required, section)
        self.assertNotIn('RMDir /r', section)
        self.assertNotIn('$UserDataRoot', section)
        self.assertNotIn('DeleteRegKey', section)
