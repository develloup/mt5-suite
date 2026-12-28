# Building and deploying native programs

<!-- release-review-required -->

> **Draft:** Review against the latest published stable release before publication.

A normal SDK consumer is a small CMake project outside the simulator
source tree. A program becomes a native module, not an executable linked
to an internal Simulator Runtime class.

## CMake targets

| Target | Use |
| --- | --- |
| `MT5Sim::plugin_api` | Public program API headers and C++23 requirement. |
| `MT5Sim::sdk` | Public runtime wrappers and library headers, including required SDK linkage. |
| `MT5TradingCommon::common` | Independent native Common/data consumer when explicitly needed. |
| `MarketForge::inference_headers` | Inference API headers for a dynamically resolved program dependency. |
| `mt5::inference` | Link a standalone consumer against the selected backend package. |

Use the exported targets, not guessed library filenames or manually copied
header/library combinations. The installed package exports
`MT5Sim::plugin_api` and `MT5Sim::sdk`; producer-internal build target names
are not the public package interface.

## Independent project layout

Create a writable directory containing the following files from this SDK
chapter:

```text
my-native-programs/
  CMakeLists.txt
  diagnostic_ea.cpp
  candle_body_indicator.cpp
```

The EA source is in [Expert Advisor tutorial](expert-advisor.md) and the
indicator source is in [Indicator development](indicator-development.md).
Use this CMakeLists.txt for both:

```cmake
cmake_minimum_required(VERSION 3.28)
project(MyNativePrograms LANGUAGES CXX)

if(NOT DEFINED MARKETFORGE_SDK_ROOT)
    set(MARKETFORGE_SDK_ROOT "$ENV{MARKETFORGE_SDK_ROOT}")
endif()
if(NOT MARKETFORGE_SDK_ROOT)
    message(FATAL_ERROR "Select a matching MarketForge SDK")
endif()
include("${MARKETFORGE_SDK_ROOT}/cmake/MarketForgeSDK.cmake")

foreach(program IN ITEMS diagnostic_ea candle_body_indicator)
    add_library(${program} MODULE ${program}.cpp)
    target_compile_features(${program} PRIVATE cxx_std_23)
    target_compile_definitions(${program} PRIVATE MT5SIM_BUILDING_PROGRAM=1)
    target_link_libraries(${program} PRIVATE MT5Sim::sdk MT5Sim::plugin_api)
    set_target_properties(${program} PROPERTIES
        PREFIX "" CXX_EXTENSIONS OFF)
endforeach()

set(MARKETFORGE_PROGRAM_ROOT "" CACHE PATH
    "Explicit local simulator workspace for installation")
if(MARKETFORGE_PROGRAM_ROOT)
    install(TARGETS diagnostic_ea
        LIBRARY DESTINATION "${MARKETFORGE_PROGRAM_ROOT}/Experts"
        RUNTIME DESTINATION "${MARKETFORGE_PROGRAM_ROOT}/Experts")
    install(TARGETS candle_body_indicator
        LIBRARY DESTINATION "${MARKETFORGE_PROGRAM_ROOT}/Indicators"
        RUNTIME DESTINATION "${MARKETFORGE_PROGRAM_ROOT}/Indicators")
endif()
```

No install destination is selected until you explicitly set the program
root. The build remains outside the simulator installation. MODULE is
appropriate for programs loaded by the host. A SHARED library can also be
used for compatible program modules; it is not necessary to link normal
EA consumers to the simulator executable.

## Configure and build

From the project directory, using the matching SDK environment:

Linux:

```bash
cmake -S . -B build -G Ninja -DCMAKE_BUILD_TYPE=Release \
  -DMARKETFORGE_SDK_ROOT="$MARKETFORGE_SDK_ROOT" \
  -DMARKETFORGE_PROGRAM_ROOT="$MT5_ROOT"
cmake --build build --parallel
```

Windows Developer Terminal, cmd.exe:

```bat
cmake -S . -B build -G "Visual Studio 17 2022" -A x64 ^
  -DCMAKE_CONFIGURATION_TYPES=Release ^
  -DCMAKE_MSVC_RUNTIME_LIBRARY=MultiThreadedDLL ^
  -DMARKETFORGE_SDK_ROOT="%MARKETFORGE_SDK_ROOT%" ^
  -DMARKETFORGE_PROGRAM_ROOT="%MT5_ROOT%"
cmake --build build --config Release
```

Check the configured SDK location and compiler in the configure output.
When moving to another SDK/major compiler, configure a new directory
rather than trusting a cached package location.

A successful build produces `diagnostic_ea.so` and
`candle_body_indicator.so` on Linux or the corresponding DLLs in the
Release output folder on Windows.

## Deploy and inspect

Stop any GUI tests/chart programs that might be using a library before
installing or replacing it. On Windows the loaded DLL may be locked.
Ensure MT5_ROOT selects the intended workspace, not a different release's
program directory. Install from the build directory:

```bash
cmake --install build --config Release
mt5sim-cpp ea check "$MT5_ROOT/Experts/diagnostic_ea.so" --root-dir "$MT5_ROOT"
```

```bat
cmake --install build --config Release
mt5sim-cpp ea check "%MT5_ROOT%\Experts\diagnostic_ea.dll" --root-dir "%MT5_ROOT%"
```

If your GUI Environment has different Experts or Indicators paths, use those
configured paths or update the Environment deliberately. Refresh or reopen
the relevant navigator. Keep custom binaries separate from bundled examples.

The same opt-in installation mechanism is used by the SDK's example
projects. Producer source projects use their own CMake options
(`MT5SIM_GUI_PROGRAM_ROOT` and `MT5SIM_SDK_PACKAGE_DIR` where supported);
do not conflate those with the standalone example options.

## Build modes and debugging

The packaged SDK is Release. Use its matching PDB/DWARF symbols and
release-compatible module settings; additional diagnostic output can be
enabled in your own code. Use a separate source qualification build if
you need an entirely different runtime configuration/CRT. See
[Testing and debugging](testing.md).
