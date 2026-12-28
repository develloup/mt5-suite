# Native SDK and Windows DLL deployment

Use the compatible suite release artifacts for your operating
system and architecture. The core inference header, library
and backend dependencies form one runtime contract.
A development SDK and a simulator EA module are not the same
as a broker-terminal EA.

## Installed layout

The all-backends managed runtime contains separate
`Libraries/Inference/<family>/` directories. The SDK archive
instead contains an `inference/<family>/` subtree for each
production backend, with its own include and library/CMake
package installation.

| Platform | Library in SDK backend subtree |
| --- | --- |
| Linux | lib/libmt5_inference.so |
| Windows | bin/mt5_inference.dll (import library lib/mt5_inference.lib) |

Each backend's CMake package is installed under
`lib/cmake/mt5-inference`. Use its explicit package directory.
Never mix the shared libraries from different backend subtrees
in one directory; the equal filenames would collide.

## CMake integration

In an independent native C++ consumer, use the installed
matching package, not the implementation's internal headers:

```cmake
cmake_minimum_required(VERSION 3.25)
project(InferenceClient LANGUAGES CXX)
set(CMAKE_CXX_STANDARD 23)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
find_package(mt5-inference CONFIG REQUIRED)
add_executable(predict predict.cpp)
target_link_libraries(predict PRIVATE mt5::inference)
```

For example choose the package from an extracted Linux SDK:

```bash
cmake -S . -B build \
  -Dmt5-inference_DIR="$SDK_ROOT/inference/lightgbm/lib/cmake/mt5-inference"
cmake --build build --parallel
```

Set SDK_ROOT to the SDK root. At execution supply the selected
backend's dependencies using the released layout. Check
the actual library identity with the CLI first. Use the
[SDK chapter](../sdk/index.md) for simulator plugin build
and dependency handling.

## Windows and MetaTrader 5

The Windows distribution pipeline also packages backend-specific
MT5 native library bundles: the archive places the selected
DLL and its companion dependencies under MQL5/Libraries.
Use the exact published asset and checksum. The bundle is
a native inference library distribution, not a complete MQL5
Expert Advisor or a trained model package.

The exported ABI returns a table of native function pointers
and a handle. The public header uses native structs and
ownership semantics. A Windows client must use compatible
calling conventions, x64 types and struct alignment and
retain the loaded module until handles are destroyed.
A native C++ adapter can wrap the ABI for a host-specific
interface. Do not assume that directly importing the function
table into MQL5 is a supported MQL5 wrapper or that the
simulator's C++ EA DLL can be attached directly to MT5.

Verify DLL dependencies and the backend family using
mt5-inference-cli.exe before attempting terminal integration.
Keep each backend with its companion native dependencies.
Do not replace an in-use library or bypass terminal security
settings to load an untrusted DLL.

## Compatibility checklist

- Exact release/architecture and backend family.
- Inference ABI 1 and candle extension 1 if using candles.
- Compatible simulator runtime and EA module (the EA requires
  runtime API at least 37 and the required callbacks; use the
  actual matching released SDK, not a guessed ABI number).
- Valid model format, ordered feature contract and identity
  preprocessing for package/candle loading.
- Required timezone database for native civil-time conversion.

See [installation](../getting-started/installation.md) for
supported platforms and release verification.
