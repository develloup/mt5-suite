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
production modules, selected JavaScript CLI and metadata. The Linux
release controller resolves the transitive npm lock once against the
verified Node archive, binds its canonical digest to the Suite lock
and retains it for draft recovery/stable promotion. Reuse from an earlier
RC requires matching Node archive pins and downloader version plus a
verified graph. The packager consumes that graph with npm ci; it does not
resolve new versions. An explicit `--dukascopy-lock` asserts equality with
the frozen graph. Network retrieval of pinned tarballs at packaging time
may still be required.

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
