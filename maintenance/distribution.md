# Distribution and installer packaging

## Packaging contract

`tools/package_suite.py` consumes the already validated native and Python
artifacts for one platform, together with the exact Suite lock. It does
not rebuild components. The input archive hashes, Suite version, lock
identity and validation evidence must match the target release.
Packaging scripts/templates live below `packaging/`.

| Deliverable | Contract |
| --- | --- |
| Linux .deb | x86-64 Ubuntu-compatible native application/runtime payload, desktop entries, SDK and managed Python setup |
| Windows x64 setup.exe | NSIS per-user installer with native simulator, inference, SDK, optional Python setup and shortcuts |
| Native runtime and SDK archives | Relocatable releases, all configured inference backends, separate SDK consumer contract |
| Python wheels/sdists | Five first-party packages and selected release dependency metadata |
| Diagnostics and checksums | Lock-bound artifact identities and installer/qualification evidence |

See `suite.json`, [build-suite.yml](../.github/workflows/build-suite.yml) and
the packaging tool for required asset names and platforms. Public release
assets must satisfy the [publication boundary](dsl-build-and-release.md)
and [licensing notices](../THIRD_PARTY_NOTICES.md).

## Installed program and workspace isolation

| Item | Linux | Windows |
| --- | --- | --- |
| Program payload | /usr/lib/marketforge | Versioned per-user program directory |
| Public commands | /usr/bin linked to installed launcher/payload | Installed bin and selected version's shortcuts / Terminal |
| Default user root | ~/.marketforge | %LOCALAPPDATA%/MarketForge or registered installer data root |
| Program marker | marketforge-runtime.layout | marketforge-runtime.layout |
| Python environment | User workspace .venv, version/profile-bound | User workspace .venv, version/profile-bound |

The runtime marker selects managed mode; ordinary development builds retain
their own defaults. Absolute `MARKETFORGE_HOME` can select a workspace.
Windows uses the registered data root where applicable. Program
replacement must preserve user data. Initialization does not fetch price
history or invent a prepared MarketStore catalog.

Bundled EA and indicator modules are discoverable alongside user programs
without overwriting their files. Libraries for LightGBM, XGBoost, CatBoost
and PyTorch have separate runtime closures under `Libraries/Inference`.
The default backend and overrides are part of the installed runtime
configuration; restart the host before switching a loaded same-name library.

## Native GUI and Python launchers

The simulator GUI is native Qt. It must start in native-only installations,
without Python, a virtual environment or a shell launcher. On Windows,
its shortcuts point directly to mt5sim-gui.exe with the installed bin
working directory, GUI PE subsystem and the Qt platform/native-style plugin.
On Linux, package links and loader paths must preserve the relative Qt
runtime layout.

Data Manager is Python/PyQt6. The Windows icon derives from the exact
SVG shipped in the Common Python wheel; the packaging check binds the ICO
to that SVG digest (normalized line endings). Its shortcut uses the
supported managed Python wrapper and windowed launch path; it must not
start the native simulator or a hidden unrelated Python environment.

For current locks (`build.data_manager_qualification_source = "component"`),
Data Manager is a required installed entry point. The qualification runner
fetches Common's `tests/test_data_manager_gui_sync_contract.py` from the exact
locked Common commit and verifies the Git blob. It executes the test under
`-I` with the installed base venv and the real desktop platform (`xcb` or
`windows`); no pytest package is installed in the production venv. The test
owns the offline synchronization scenario, native inputs, MarketStore and
all record-level assertions. The Linux runner supplies Xvfb and the German
numeric locale; the Windows runner must provide the equivalent native locale.
The Suite consumes the test's relative store path and expected tick/bar counts,
then replays that same disposable store using the installed C++ simulator.
It checks the actual CLI inputs, completion and matching counts, not SQLite,
Parquet, MarketStore layout or individual Common assertions.

The release gate requires the component test's repository/commit/path and
successful execution, GUI platform/window/icon evidence, and matching replay
counts for `fresh` and (when requested) `upgrade`. Missing source, a failed
component process, missing handoff or a failed simulator replay fails the
qualification. Historical locks retain their historical evidence contract;
when rerunning them the original qualification recipe is fetched from the
frozen Suite commit if the old Common metadata exports the Data Manager.
No test sources or fixture data enter the production package. Both pinned
Python recipes are fetched by `tools/fetch_qualification_sources.py` in one
read-only credential step before the actual tests run.

Each Python console entry point retains its original command name.
Managed direct launch and Terminal invocation select the matching
release/profile venv; stale versions, mismatched markers or entry
points are rejected. The generated launcher must forward arguments to the
actual wheel entry point under the intended interpreter.

MarketForge Terminal isolates the selected installed venv and native bin
from unrelated developer venv/Conda, path, MT5, Qt, Node and compiler
overrides as specified by the launcher. It does not modify global PATH
or install packages at startup. Windows Developer Terminal additionally
initializes the selected MSVC and SDK context.

Native-only Windows installation and Linux installation without Python
recommendations are supported. Python can be configured later in the
selected version's workspace. The installed setup records version,
profile, installation identity and paths; its doctor inspects that
environment. The managed environment is distinct from the CI wheelhouse.

## Bundled Node and Dukascopy CLI

The managed Linux and Windows installations provision a bundled Node
executable under the program directory's `runtime/node`, using the
version and archive SHA-256 declared in the frozen lock. Verify archive
hashes before extracting/executing and retain matched license text and
runtime identity metadata. The packager can accept an explicitly
supplied official archive through `--node-archive`, but the same pinned
hash verification remains mandatory.

`runtime/dukascopy` contains the frozen downloader npm dependency graph,
production modules, selected JavaScript CLI and metadata. The maintained
Suite manifest selects `build.external_runtime_source = "component"`;
Common Python owns the exact downloader package requirement. During freeze,
the controller reads `tool.marketforge.external-runtime.dukascopy.package`
from `pyproject.toml` at the pinned Common commit. A missing, unsupported,
unpinned or conflicting requirement fails before npm resolution. The Suite
must not independently pin `build.dukascopy_node` in the maintained manifest.
The frozen lock retains that field as a validated, generated projection for
installer compatibility; older locks without the source policy remain valid.

The Linux release controller resolves the transitive npm lock once against the
verified Node archive, binds its canonical digest to the Suite lock
and retains it for draft recovery/stable promotion. Reuse from an earlier
RC requires matching Node archive pins and downloader version plus a
verified graph. The packager consumes that graph with npm ci; it does not
resolve new versions. An explicit `--dukascopy-lock` asserts equality with
the frozen graph. Network retrieval of pinned tarballs at packaging time
may still be required.

To update the downloader, edit Common Python's
`external_runtime.dukascopy.version` in `paths/conventions.json`, run its
`python scripts/sync_conventions.py` and commit the updated projections.
Freeze a new Suite candidate with that component commit. Do not edit the
Suite manifest or tests to specify the package version; use a new candidate
identity if the previous baseline was frozen. Stable promotion preserves
the entire RC npm graph. This adapter currently accepts exact stable
Dukascopy versions (positive major, numeric minor and patch), not npm
ranges, tags, or prerelease versions. Node archive version/hash changes are
still Suite-owned runtime provisioning changes.

### Component-owned offline downloader test

`build.dukascopy_qualification_source = "component-v2"` selects the Common
Python test at `tests/test_dukascopy_private_runtime_integration.py` from
its frozen commit. The installer qualification fetches that one source
file before running installed programs, verifies its Git blob identity,
and executes it with the installed wheel's isolated Python interpreter
and the exact bundled Node executable. This test is required on fresh
installation and on upgrade (when configured); failure, missing source,
or missing evidence fails qualification. It does not install pytest or
ship test code in the production payload. Local Common pytest runs also
exercise the same test when Node is available (`MT5_TEST_NODE` can specify
an executable). No provider requests occur. The Suite's own probe only
checks the installed venv, marker, package version and Node/CLI resolution.
The release evidence separates `integration` (installed wheel/runtime
identity and marker resolution) from `component_test` (pinned repository,
commit, test path, package and successful process exit). Component-specific
assertions and diagnostics belong to Common and its command log; the Suite
no longer requires particular tick counts or coverage results. The legacy
`component` policy retains the combined S2a report contract. Historical locks
without either policy fetch their original Suite probe from the pinned Suite
commit. Both historical contracts remain verifiable.

Retain package-lock, runtime identities, inventories of notices/license
files and SHA-256 evidence for installed files. Missing license declarations
or notices are flagged for review, not declared compliant automatically.

All managed entry points identify the actual program root
(`MARKETFORGE_INSTALL_ROOT`) separately from the data root.
Common Python invokes the bundled Node/JS CLI by explicit path.
No global npm/npx installation or download at application startup is
required; the bundled executable is not exported on PATH. Missing or
incompatible bundled tooling fails in managed mode instead of falling back
to a global tool. Standalone component development may use a different
provider setup under its own contract.

## Packaging and qualification

Build under the target OS using verified staged artifacts, in a disposable
workspace. Example invocation form (actual paths required):

```bash
python -I tools/package_suite.py --platform linux \
  --lock .marketforge/lock.json --native /path/to/validated-native \
  --python /path/to/validated-python --output /path/to/new-packages
```

The corresponding Windows build runs on the configured Windows runner
with its native inputs and installer tooling. The source checkout is not
the installation target. Initial installation, reinstall, removal and
any explicitly configured upgrade are qualified in disposable environments.
See [verification](verification.md).

The standalone SDK has its own included [README](sdk.md) and relocated
consumer gate. Users should refer to the public handbook for installation
and SDK application development rather than this internal packaging guide.

### Component-owned workspace conventions (S5)

New release baselines (`build.workspace_source = "component"`) freeze the
workspace projection of Common Python's `paths/conventions.json` at the locked
component commit. The lock records the source repository, commit, file path,
SHA-256 (normalized LF), semantic workspace keys, directory names, environment
mapping and a projection digest. The Git blob is verified when fetched; source
preparation and the packaged Common wheel must match the frozen source and
projection. Private MarketStore names and unrelated dependency settings are
not included in the projection.

The stdlib-only `packaging/python/workspace_layout.py` adapter serves the Suite
build, packaging, installed Python bootstrap and integration checks. Windows
installation uses a generated `workspace.nsh`; native Python launchers consume
the generated relative `python_environment` paths from `distribution.json`.
The Python bootstrap verifies those paths against the installed Suite lock.
Neither bootstrap nor packaging needs to import Common. `MT5_ROOT` remains
the existing public root environment interface unless Common explicitly
specifies a root environment name. Suite-owned venv keys, pointers, installer
paths and output subdirectory provisioning remain Suite responsibilities.

To add a shared workspace directory, add its semantic key and name to Common's
registry, optionally add its environment mapping, regenerate Common bindings,
and commit Common before freezing a new Suite baseline. Generic provisioning
and environment export consume the expanded registry automatically. New
semantic consumers may still require code changes; this is not a migration of
existing user data. Existing physical names are unchanged by S5. Historical
locks without the new policy retain the legacy compatibility recipe; new
builds, packaging and actual qualification require the frozen projection.
