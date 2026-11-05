"""Generate authentic P30 DSL ZIPs for release-contract tests."""
from pathlib import Path
from tempfile import TemporaryDirectory
from test_package_dsl_release_p30 import pkg, stage_fixture


def write_dsl_zip(path: Path) -> str:
    with TemporaryDirectory() as temporary:
        stage = stage_fixture(Path(temporary))
        return pkg.package_release(stage, path)


def write_dsl_attestation(folder: Path, lock: dict) -> None:
    """Synthetic, internally consistent offline runtime for isolated assembly tests."""
    import importlib.util
    import json
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    spec = importlib.util.spec_from_file_location('test_p34_attestation', root / 'tools/dsl_build_attestation.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    runtime = {'schema_version': 1, 'offline': True,
               'installed': {name: '1.0.0' for name in module.INTERNAL},
               'environment': {'suite_wheels': {name: 'a' * 64 for name in module.INTERNAL},
                               'external_wheels': {'pyyaml': 'b' * 64},
                               'base_environment_sha256': 'c' * 64,
                               'selection_manifest_sha256': 'd' * 64}}
    runtime_file = folder / 'dsl-python-runtime.json'
    runtime_file.write_text(json.dumps(runtime, sort_keys=True) + '\n', encoding='utf-8')
    archive = folder / f"marketforge-{lock['version']}-dsl-configurations.zip"
    # Import the Suite's canonical lock digest without depending on sys.path.
    from importlib.util import spec_from_file_location, module_from_spec
    mf_spec = spec_from_file_location('fixture_marketforge_p34', root / 'tools/marketforge.py')
    mf = module_from_spec(mf_spec)
    mf_spec.loader.exec_module(mf)
    attestation = module.create(lock, mf.digest(lock), archive, runtime_file)
    (folder / 'dsl-build-attestation.json').write_text(json.dumps(attestation, sort_keys=True) + '\n', encoding='utf-8')
