# Getting started with the C++ SDK

<!-- release-review-required -->

> **Draft:** Review against the latest published stable release before publication.

Use the SDK matching the exact installed MarketForge Suite release and
platform. The simulator binary and the SDK must be treated as a coordinated
installation. In particular do not mix headers from a development branch
with a released runtime.

## Get the matching developer SDK

The managed installation places the SDK below its installation directory
(`sdk`). Standalone archives for v1.1.0 are:

| Platform | Archive |
| --- | --- |
| Linux x64 | `marketforge-v1.1.0-sdk-linux-x64-all-backends.zip` |
| Windows x64 | `marketforge-v1.1.0-sdk-windows-x64-all-backends.zip` |

Use the [release downloads](../getting-started/installation.md) and verify
the actual extracted SDK's `VERSION` and `marketforge-sdk.json`. Extract
into a new directory rather than replacing an unrelated SDK.

### SDK contents

| Path | Purpose |
| --- | --- |
| `include/mt5sim/` | Public Program ABI, MQL5 runtime wrappers and Standard Library. |
| `include/mt5trading/` | Common C++ public headers. |
| `lib/`, `bin/` | Platform-specific link/runtime libraries and package files. |
| `dependencies/` | Prebuilt release dependency headers, libraries and CMake packages. |
| `inference/<family>/` | One independent inference API package per backend. |
| `cmake/MarketForgeSDK.cmake` | SDK identity, toolchain and package selection. |
| `examples/` | Small independent native consumer projects and presets. |
| `example-sources/` | Additional producer source projects when included by the release. |
| `symbols/` | Matching release debug symbols. |

The SDK does not redistribute a compiler, IDE, complete third-party debug
libraries or training datasets. No Qt development installation, vcpkg
checkout or Python environment is required to build the supplied C++
examples with the packaged SDK.

## Toolchain

| Requirement | Linux | Windows |
| --- | --- | --- |
| Architecture | x86_64 | x64 |
| Language | C++23 | C++23 |
| Compiler | GCC major matching SDK identity | VS 2022 x64 MSVC toolset (or compatible) |
| Configuration | Release | Release, dynamic CRT /MD |
| CMake | 3.28 or newer | 3.28 or newer |
| Generator in example presets | Ninja | Visual Studio 17 2022 |

The SDK helper enforces compatible compiler/platform/architecture and
release configuration. On Linux it reads the producer GCC major version
from the SDK identity. Do not assume both GCC 14 and GCC 15 can consume the
same binary SDK interchangeably.

Release configuration does not prevent debugging: the SDK includes release
symbol information. Do not link the SDK's Release libraries against the
MSVC debug CRT.

## Linux setup

For a standalone SDK choose its actual extraction directory as
`MARKETFORGE_SDK_ROOT`. For a managed installation use the installed SDK
path. Example (replace the path with your extraction):

```bash
export MARKETFORGE_SDK_ROOT="$HOME/SDK/MarketForge/v1.1.0"
cat "$MARKETFORGE_SDK_ROOT/VERSION"
cat "$MARKETFORGE_SDK_ROOT/marketforge-sdk.json"
cmake --version
g++ --version
ninja --version
```

If the installed SDK identity requires a different available GCC version
than the default compiler, select it explicitly before the first CMake
configuration (for example `CC=gcc-14 CXX=g++-14` for a GCC 14 SDK).
Use a new build directory when changing compiler or SDK.

The optional `install-sdk.sh --prefix <prefix>` script in a standalone
SDK supports conventional versioned installation. It refuses to overwrite
an existing version or header alias. An extracted SDK works directly; no
system installation is necessary.

## Windows setup

Install Visual Studio 2022 or compatible Build Tools with Desktop
development with C++, the x64 MSVC toolset, Windows SDK and CMake.

Open **MarketForge Developer Terminal** from the installed Start Menu.
It resolves the current x64 toolchain and sets `MARKETFORGE_SDK_ROOT`.
For an independently extracted SDK, run its `Developer-Terminal.cmd` or
register a versioned shortcut using `Register-Developer-Terminal.ps1`.
The standalone terminal does not need Python activation.

In cmd.exe:

```bat
echo %MARKETFORGE_SDK_ROOT%
type "%MARKETFORGE_SDK_ROOT%\VERSION"
type "%MARKETFORGE_SDK_ROOT%\marketforge-sdk.json"
where cl
cmake --version
```

If the compiler is missing, install the matching toolchain and reopen the
developer terminal; replacing MarketForge itself is not necessary.

## Build the supplied examples

Copy the SDK's `examples` directory into a writable, new development
directory. Do not edit the installed example files as your only copy.

Linux:

```bash
cd /path/to/your/copied/examples
cmake --preset linux-gcc-release
cmake --build --preset linux-gcc-release
ctest --preset linux-gcc-release
```

Windows Developer Terminal:

```bat
cd /d C:\path\to\your\copied\examples
cmake --preset windows-msvc-release
cmake --build --preset windows-msvc-release
ctest --preset windows-msvc-release
```

The examples build a no-trade EA, a close-price indicator, an
inference-dependency EA, an inference client and a custom provider/client.
The program SDK checks inspect exported modules; a successful CTest does
not substitute for a full historical test of a custom program.

To deploy the example modules, explicitly set MARKETFORGE_PROGRAM_ROOT
as described in [Building and deploying programs](build.md). Otherwise
the example installation does not write into a user program directory.

## What's next?

Create an independent CMake project and use the two tutorials:

- [Expert Advisor tutorial](expert-advisor.md)
- [Indicator development](indicator-development.md)

Retain the SDK version/identity alongside your project build configuration.
