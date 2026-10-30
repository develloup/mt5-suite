# C++ CI: Shared Common + LightGBM

This workflow adds native builds alongside the existing Python workflow. It does
not publish releases or build MQL5 EAs. Linux x64 (Ubuntu 24.04/GCC) and Windows
x64 (Windows 2022/MSVC) are separate jobs; Qt GUI, OpenCL and ONNX are disabled
for this first build. Inference is always compiled with the LIGHTGBM backend.

## Source and dependency configuration

`suite-cpp.json` names the four repositories. A short repository name uses the
suite repository's GitHub owner; `owner/repository` is also supported. No new
repository variables are required. The initial component refs are `main` so the
first run can pick up the accompanying component patches. For a fixed baseline,
replace those refs with full commit SHAs. Each run records the actually checked
out SHAs in `reports/sources-resolved.json`.

External native dependencies are pinned:

- vcpkg commit `ef7dbf94b9198bc58f45951adcf1f041fcbc5ea0` (2025.06.13 registry),
  also used as the manifest baseline;
- LightGBM commit `8f7036f03627054d5a54a6f965b13f4b9ff2cb63` (v4.7.0), including
  its pinned submodules;
- Release-only dynamic vcpkg triplets: Arrow/Parquet, CLI11, SQLite, OpenSSL,
  zlib and curl. Arrow's cloud/CUDA features are not enabled;
- native LightGBM CPU build: GPU/CUDA/ROCm/MPI/OpenMP disabled for this initial
  dependency set. Additional inference backends are not built.

The cache stores vcpkg dependency binaries, not component builds. vcpkg retains
its own compiler/ABI cache keys. Runner images/compiler patch levels can change;
this is a recorded source baseline, not a bit-for-bit reproducibility guarantee.

For private repositories, extend the existing fine-grained `SUITE_READ_TOKEN`
selection to all four C++ repositories, with Contents read access. No write
permissions are needed. `GITHUB_TOKEN` is sufficient only when it can actually
read the configured repositories.

## Independent build boundaries

The build uses separate CMake build directories and an install prefix:

1. Build/install the pinned native LightGBM dependency.
2. Build/test/install Common as SHARED. Common's installed package exports
   `MT5TradingCommon::common`, headers, DLL import definitions and its dependencies.
3. Build/test/install the inference shared library and CLI against installed
   LightGBM. The analysis harness is disabled in this first CI configuration.
4. Build the simulator against installed Common, then install its public SDK.
   Common sources are never added to the simulator build.
5. Build/test/install all 13 C++ EA modules against the installed simulator SDK
   and inference headers. Windows EA entry points are exported.
6. Build/run a separate SDK consumer using only installed CMake packages. It
   verifies that Common is an imported shared-library target and calls its API.

Release-build contract tests retain assertions (`-UNDEBUG` or `/UNDEBUG`). Common,
inference and EA CTest tests are run in full. The simulator initially runs four
selected core contracts: indexed cursor, closed CopyRates, profit-factor output
and path validation. The large remaining simulator test catalog is not part of
this first native workflow; a green run must not be interpreted as full test
coverage of every simulator subsystem.

Local source inclusion remains supported. Both
`MT5SIM_USE_LOCAL_TRADING_COMMON` and `MT5_INFERENCE_USE_LOCAL_TRADING_COMMON`
default to ON for local development; `MT5_TRADING_COMMON_SOURCE_DIR` overrides
the sibling Common checkout. These switches choose source versus installed
package, independently of Common's static/shared build option.

The workflow explicitly sets both source-inclusion switches OFF and
`MT5_TRADING_COMMON_BUILD_SHARED=ON`. Local Common defaults to static (OFF).
The export macro is empty when its shared-mode definition is absent or zero;
DLL export/import attributes are emitted only for shared Windows builds.

## Runtime and integration checks

Runtime DLL/shared-library dependencies are collected explicitly. Missing native
dependencies fail packaging. Linux libraries receive relative loader paths;
Windows DLLs are put next to the executables. Build/test loader paths are removed
for the relocated-package checks.

The workflow starts the relocated simulator CLI, verifies the inference backend,
and checks all EA modules with `ea check --library-path <runtime bin/lib>`.
`ea info` accepts the same option.

A final real simulator replay uses a deterministic synthetic EURUSD M5 fixture:
6,000 ticks and matching canonical UTC M1 partitions, plus a fixed, small
LightGBM model. The replay must complete and execute trades. This checks loading,
features, predictions and trade execution together; it is not a model-quality
benchmark or an evaluation on real Dukascopy prices. The fixture generator uses
only Python's standard library; Python ML packages/CUDA are not installed here.

## Workflow artifacts

`mt5-cpp-ubuntu-24.04-lightgbm` and `mt5-cpp-windows-2022-lightgbm` contain:

- runtime ZIP: executable simulator, installed EA modules, Common, inference and
  their required redistributable libraries;
- SDK ZIP: install tree with headers, import/link libraries, CMake packages and
  the native dependency SDK under `dependencies/`;
- Windows only: `mt5-inference-mt5-windows-x64-lightgbm.zip`, with the exact same
  inference DLL and its dependency closure under `MQL5/Libraries/`;
- reports: resolved SHAs, dependency versions, CTest/JUnit, CMake caches, command
  log, loader checks, integration inputs/results and final success/failure status.

The MT5 DLL ZIP is a binary deliverable. This source snapshot has no MQL5 `.mqh`
adapter for the function-table API; generating a compatible flat MQL5 adapter is
an explicit subsequent task. No dummy `.mqh` files or MQL5 EAs are manufactured.
MQL5 EA compilation/testing stays in its own workflow or MetaEditor.

The inference DLL is built once. The simulator-runtime and MT5 packages copy that
same Windows binary and compare its SHA-256; there is no second inference build.
Every package also includes the resolved source manifest and file checksums.

Linux targets Ubuntu 24.04 x64 and still needs the compatible system glibc and
libstdc++ runtime. Windows needs the compatible Microsoft Visual C++ x64 runtime;
this initial archive does not install the VC Redistributable. SDK consumers must
use a compatible compiler, Release configuration and C++ runtime. Configure a
consumer with both `<sdk>` and `<sdk>/dependencies` in `CMAKE_PREFIX_PATH`; set
its development loader path to the corresponding `bin`/`lib` directories.

GUI, Windows installer, `.mqh` adapter, release version injection/publishing and
other inference model backends remain separate follow-up steps.
