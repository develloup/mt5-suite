import importlib.util
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
def load(name,path):
    spec=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
mf=load('mf',ROOT/'tools/marketforge.py');package=load('package',ROOT/'tools/package_suite.py')


class DistributionContracts(unittest.TestCase):
    def test_manifest_versions_qt_and_only_two_packaging_jobs(self):
        lock=mf.freeze(mf.read(ROOT/'suite.json'),'a'*40,lambda repo,ref:'b'*40)
        output=mf.outputs(lock)
        self.assertEqual(output['qt_version'],lock['build']['qt']['version'])
        matrix=json.loads(output['package_matrix'])['include']
        self.assertEqual([x['platform'] for x in matrix],['linux','windows'])
        self.assertEqual(len(matrix),2)
        broken=json.loads((ROOT/'suite.json').read_text());broken['build']['qt']['version']='latest'
        with self.assertRaises(ValueError):mf.validate(broken)

    def test_windows_launcher_preserves_unicode_path_and_arguments(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);(root/'python').mkdir()
            config={'version':'v1.0.0-rc1','lock_digest':'a'*64,'supported_versions':['3.12','3.13','3.14'],'entry_points':{'mt5-probe':'fixture'}}
            package.launchers(root,config,'windows')
            launcher=(root/'bin/mt5-probe.cmd').read_text()
            self.assertIn('chcp 65001',launcher)
            self.assertIn('chcp %MF_OLD_CP%',launcher)
            self.assertIn('tokens=1 delims=. ',launcher)
            self.assertNotIn('set "MF_OLD_CP=%%C"',launcher)
            self.assertIn('"%MF_VENV%\\Scripts\\mt5-probe.exe" %*',launcher)
            self.assertNotIn('pip install',launcher)

    def test_linux_deployment_keeps_desktop_plugins_and_notices(self):
        qt=load('qt_runtime',ROOT/'tools/qt_runtime.py')
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);sdk=root/'sdk';runtime=root/'runtime';licenses=root/'licenses'
            (sdk/'plugins/platforms').mkdir(parents=True);(runtime/'bin').mkdir(parents=True);licenses.mkdir()
            for name in ('libqxcb.so','libqoffscreen.so','libqminimal.so','libqeglfs.so'):(sdk/'plugins/platforms'/name).write_bytes(name.encode())
            (licenses/'.complete').write_text('6.8.3');(licenses/'LICENSE.txt').write_text('fixture notice')
            with patch.object(qt.sys,'platform','linux'),patch.dict(os.environ,{'MARKETFORGE_QT_LICENSES':str(licenses)}):
                qt.deploy(sdk,runtime,lambda args:self.fail('Linux plugin staging must not invoke Windows tooling'))
            self.assertEqual({p.name for p in (runtime/'bin/plugins/platforms').iterdir()},{'libqxcb.so','libqoffscreen.so','libqminimal.so'})
            self.assertEqual((runtime/'licenses/qt/LICENSE.txt').read_text(),'fixture notice')
            self.assertIn('Plugins=bin/plugins',(runtime/'bin/qt.conf').read_text())


if __name__=='__main__':unittest.main()
