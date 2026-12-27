"""Static installer contract; real NSIS execution is qualified on Windows."""
from pathlib import Path
import re
import unittest

SCRIPT = (Path(__file__).resolve().parents[1] / 'packaging/windows/installer.nsi').read_text()


class WindowsUpgradeOptionTests(unittest.TestCase):
    def test_removal_is_opt_in_and_runs_after_setup(self):
        start = SCRIPT.index('Section /o "Andere installierte MarketForge-Versionen entfernen" RemoveOld')
        self.assertGreater(start, SCRIPT.index('Section "Python-Werkzeuge einrichten'))
        # Test that the option uses the actual command line, not a particular
        # NSIS register which may be reused by an unrelated option handler.
        parameter = re.search(r"(?m)^\s*\$\{GetParameters\} (\$\w+)\s*$", SCRIPT)
        self.assertIsNotNone(parameter)
        option = re.search(r'(?m)^\s*\$\{GetOptions\} (\$\w+) "/REMOVEOLD" (\$\w+)\s*$', SCRIPT)
        self.assertIsNotNone(option)
        self.assertEqual(option.group(1), parameter.group(1))
        self.assertRegex(SCRIPT[option.end():],
                         r'^\s*\$\{IfNot\} \$\{Errors\}\s+!insertmacro SelectSection \$\{RemoveOld\}\s+\$\{EndIf\}')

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

    def test_registry_enumeration_checks_empty_name_before_increment(self):
        section = SCRIPT.split('RemoveOld\n', 1)[1].split('SectionEnd', 1)[0]
        self.assertRegex(section, r'EnumRegKey[^\n]*\n[\s\S]*?!insertmacro MarketForgeStopAtRegistryEnd \$OldKey\s+IntOp \$OldIndex')
        shared = (Path(__file__).resolve().parents[1] / 'packaging/windows/installer-preflight.nsh').read_text()
        self.assertIn('${If} ${Key} == ""\n    ${ExitDo}', shared)
