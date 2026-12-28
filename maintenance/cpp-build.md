# Native C++ builds and SDK staging

## Production configuration

The native matrix uses Linux x64 and Windows x64, with the runner settings
from `suite.json`. Linux selects a complete GCC 15 pair if available,
otherwise provisions GCC 14 C and C++ compilers; Windows uses the MSVC
x64 toolchain. Verify the actual compiler identity in each CMake build.
Clang qualification is not an extra published native distribution.

Dependencies and versions are pinned by the manifest and lock, including
vcpkg, Qt, LightGBM, XGBoost, CatBoost and LibTorch. CMake, Ninja, Qt and
toolchain setup use the workflow's selected versions. OpenCL/ONNX and
other optional backend features are not inferred merely from installed
libraries. The release builds the four configured CPU inference families
as separate compatible libraries with their own dependency closures.

The native build job is reusable through
[build-cpp.yml](../.github/workflows/build-cpp.yml); manual standalone
validation uses [build-cpp-standalone.yml](../.github/workflows/build-cpp-standalone.yml).
The main driver is `tools/build_cpp_suite.py`.

## Build order and boundaries

| Stage | Contract |
| --- | --- |
| vcpkg and native dependency provisioning | Locked manifests, dynamic release triplets, matching architecture and compiler |
| Common C++ | Build, test and install shared Common with installed CMake exports |
| Inference | Build/test each family and CLI against matching native SDK; separate family prefixes |
| Simulator | Build/test against installed Common; install public SDK and simulator runtime |
| EA | Build/test/install native program modules against installed SDK and inference headers |
| Indicator | Build/test/install native indicators against installed SDK |
| Consumer and runtime packaging | Validate installed CMake targets, dependencies, Program API, runtime and standalone SDK |

Production builds use separate CMake build directories and isolated
staging prefixes. They set installed Common consumption rather than
including sibling Common sources and enable Common shared library
exports. Use the selected component production presets, absolute SDK
and install paths, and an isolated vcpkg/Qt package search environment.
Do not install into developer `~/.local`, system paths, the managed
workspace or existing market data.

CMake compiler selection is recorded after configuration and compared
with the selected production pair. A partial compiler installation must
fail before spending time on vcpkg and backend compilation.

For an authorized local locked checkout:

```bash
python -I tools/marketforge.py prepare --scope cpp
python -I tools/build_cpp_suite.py build
```

Use the current driver options and provisioned matching dependencies.
This is not a command for installing the public application.

## Dependencies and cache policy

- vcpkg dependency identity binds baseline, manifest, overlay triplets and
  measured toolchain/runner settings; vcpkg additionally verifies package
  ABI identity. Restore cache only as dependency input.
- Linux ccache is bounded to 1 GiB and keyed by the native dependency
  identity. No relaxed hashing or version stripping is used. Cache stats
  are emitted even after failure. Linking, installation, qualification
  and packaging still run. Windows uses the normal native path.
- Record actual backend commits and vendor archive checksums in build
  provenance. A source lock on its own does not guarantee byte-identical
  runtime binaries on changing hosted images.
- Don't authorize reuse of already-built MarketForge binaries across
  release candidates based solely on a successful dependency-cache hit.

## Qt and deployment

The Linux runtime package list is centralized in
[cpp/qt-linux-runtime-packages.json](../cpp/qt-linux-runtime-packages.json).
The build validates the selected Qt runtime/plugin dependency closure.
Windows build and CTest subprocesses need the selected Qt bin directory
in PATH; relocated-runtime checks intentionally remove producer paths.
Missing DLLs, shared-library dependencies, plugins or native module
exports must cause a failed build or qualification.

Packaging retains relative shared-library lookup on Linux and relocatable
DLL/runtime layout on Windows. Separate inference families have the same
public symbols and must not be combined into a single runtime directory.

## Native test gates

The driver uses assertions in Release qualification (including
`-UNDEBUG` or `/UNDEBUG` where applicable). Component tests run according
to the driver; the simulator has selected core contract tests. A
successful native CI job does not mean the entire simulator test catalog
was executed. Inspect the actual CTest commands and evidence.

Checks include installed CMake package consumption, module loading,
Program API type/version and required callbacks, inference family/ABI,
relocated simulator and GUI startup, and synthetic market replay.
The LightGBM end-to-end replay is an integration check rather than a
model performance benchmark. The SDK gate compiles and executes
independent example consumer projects against the relocated SDK for all
four inference families.

## Native artifacts and SDK

The release transport preserves validated runtime/SDK archive identity,
compiler/dependency provenance, symbol files and verification evidence.
Runtime payloads contain the simulator, chart replay host, supported EA
and indicator modules, Common, Qt and per-family inference libraries.
The SDK provides headers, CMake exports, link/runtime dependencies,
standalone examples and release debug symbols, not producer source
checkouts or a compiler distribution.

`tools/sdk_release.py` stages the SDK in a new directory and copies
[maintenance/sdk.md](sdk.md) as the archive's README.md. Keep this file
usable without the Suite repository. The SDK qualification relies only on
the relocated installed artifacts, not producer include/build paths.

The downstream installer job does not rebuild native components. See
[distribution](distribution.md) and [verification](verification.md).
