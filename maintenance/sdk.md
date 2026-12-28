# MarketForge C++ SDK

The SDK is installed as a mandatory part of MarketForge under `<installation>/sdk`. The versioned standalone SDK ZIP is also available for independent use. Use the SDK for exactly the installed Suite version and platform (including the release-candidate suffix). Producer repositories, a vcpkg checkout, Python and Qt development headers are not needed to develop an EA, indicator or inference C API consumer.

## Contents

- Public C++23 simulator and Common headers, static SDK network library, Common shared library and their exported CMake targets.
- Release-only vcpkg dependency headers, libraries and CMake package files.
- Four independent Inference C API SDKs: headers, CMake packages, Windows import libraries and matching runtime dependency closures. The vendor training SDKs are not needed or shipped.
- Own release symbols: Windows PDBs, Linux compact DWARF line information in separate .debug files. Third-party debug libraries are not included.
- Standalone examples and SDK setup scripts; no compiler/IDE is redistributed.

## Linux (GCC 14 or 15 x64)

For a standalone installation, extract the SDK archive into a fresh directory. It is usable directly; set MARKETFORGE_SDK_ROOT to that directory. For an optional conventional system-wide SDK installation, run the supplied script from the extracted tree with sufficient permissions:

    ./install-sdk.sh --prefix /usr/local

The SDK is installed under /usr/local/lib/marketforge/sdk/<version>, with public headers exposed under /usr/local/include/marketforge/<version>. Use --prefix /usr if desired, or a separate writable prefix. The installer refuses to overwrite an existing version or header alias. DESTDIR supports staging without installing into system directories. The root of the installed SDK is MARKETFORGE_SDK_ROOT. The simulator's existing development tree and ~/.local are not modified.

Copy the examples folder to a writable project directory and run:

    export MARKETFORGE_SDK_ROOT=/usr/local/lib/marketforge/sdk/v1.1.0
    cmake --preset linux-gcc-release
    cmake --build --preset linux-gcc-release
    ctest --preset linux-gcc-release

Replace the illustrative v1.1.0 path with the version in the archive VERSION file. GCC 14 or 15, CMake >= 3.28 and Ninja must already be installed.

## Windows (Visual Studio 2022 x64)

Install Visual Studio 2022 or compatible MSVC Build Tools with **Desktop development with C++**, the x64 MSVC toolset, Windows SDK and CMake tools. Extract the SDK into a versioned directory, for example:

    %LOCALAPPDATA%\MarketForge\SDK\v1.1.0

Replace the illustrative version directory with the actual archive version. For the regular Windows installation, open MarketForge Developer Terminal from the Start Menu or desktop. It activates the configured Python environment, sets MARKETFORGE_SDK_ROOT to the installed SDK, and discovers MSVC x64 at each launch. If MSVC is missing, install the C++ Build Tools and reopen the terminal; no MarketForge reinstall is needed. The SDK shortcut opens the installed SDK directory. The standalone SDK can also be extracted elsewhere. Run Register-Developer-Terminal.ps1 from that SDK using PowerShell (or run Developer-Terminal.cmd directly). Registration adds a versioned **MarketForge Developer Terminal** Start Menu shortcut and copies the examples once to the user's MarketForge\Projects\<version>\Examples without replacing existing projects.
The terminal locates MSVC using vswhere, activates the x64 developer prompt and sets MARKETFORGE_SDK_ROOT only in that process. No Python activation.

In that terminal:

    cd Examples
    cmake --preset windows-msvc-release
    cmake --build --preset windows-msvc-release
    ctest --preset windows-msvc-release

Or open the copied Examples folder in Visual Studio via File > Open > Folder, select the windows-msvc-release CMake preset and build Release. If opening Visual Studio independently, set MARKETFORGE_SDK_ROOT in a local CMakeUserPresets.json or launch Visual Studio from the developer terminal. The SDK supports only Release, with /MD on Windows. For multi-config generators set CMAKE_CONFIGURATION_TYPES=Release; for single-config generators set CMAKE_BUILD_TYPE=Release. Separate release debug symbols remain available.

## Projects and module installation

Include the SDK's cmake/MarketForgeSDK.cmake after calling project(). It checks production compiler/architecture and release ABI requirements, selects the SDK package roots, and provides MT5Sim::sdk, MT5Sim::plugin_api, MT5TradingCommon::common, mt5::inference, and MarketForge::inference_headers. Explicitly select a different standalone inference backend using -DMARKETFORGE_INFERENCE_BACKEND=xgboost at configure time (or catboost/pytorch/lightgbm). Do not link multiple same-name backends into one process.

The example EA does not trade, the example indicator plots close prices, the inference EA declares the native dependency and checks the ABI at OnInit, and the standalone inference client links through the selected CMake package. For EAs using inference, link only the inference headers and declare the native dependency, letting the simulator choose its installed family. The standalone client links the DLL/.so directly. A separate example_inference shared library implements a minimal custom provider with a unique filename and a custom_client test. It echoes one feature without trading; this is a C ABI tutorial, not a trained model. Do not overwrite any shipped mt5_inference backend with it. CTest configures the correct DLL search path on Windows; to run the executable directly, prepend the selected SDK inference/<family>/bin to PATH for that process or terminal only.

To copy examples to the simulator, configure with an explicit -DMARKETFORGE_PROGRAM_ROOT=<managed user directory> before building, then cmake --install <build-directory> --config Release. Without that option, the example installation writes nothing. Experts, Indicators and the custom provider (Libraries) are placed in their corresponding directories.

The public Program API and simulator runtime API versions must match the host. For debug symbols, Windows PDBs are in symbols/<component>; Linux symbols retain runtime-relative paths below symbols/. They correspond to the Release build.

The Suite compiles these standalone projects from a relocated SDK, checks their exported ABI and indicator output, and executes the inference EA through the packaged simulator for each of the four inference families.

### Windows data directory

The installer offers a separate data directory and records it per installed
version in the current user's uninstall registration (`DataRoot`). Silent
installation accepts `/DATAROOT="D:\MarketForge Data"`. The managed launchers
use an explicit `MARKETFORGE_HOME` override, then the registered directory,
then the default under LOCALAPPDATA. Python setup invoked by the installer
uses the selected directory explicitly. Existing data are not moved or deleted.
The simulator shortcut uses a native-program launcher (no Python required).
Direct native executable calls should use the MarketForge Terminal or set
`MARKETFORGE_HOME` explicitly. Output directory environment variables are
provided to tools; individual tool adoption is a separate component change.
