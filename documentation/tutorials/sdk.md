# Your first EA and indicator

Develop two independent, non-trading native modules with the
released SDK. The first exercises EA event delivery; the second
exercises indicator buffers and graphical calculation callbacks.

This is user application development, not a build of the simulator
or the suite. A producer repository checkout is not required.
Use the released SDK matching the exact installed runtime.

## 1. Prepare the development environment

Follow [Getting started with the C++ SDK](../sdk/getting-started.md).
You need a compatible C++23 toolchain, CMake and the installed SDK
environment. Complete the short EURUSD historical data preparation
in [Your first market data](market-data.md) for the actual replay.

Use the SDK path from the installed environment, not headers
copied from a development branch. On Windows use the matching
MSVC runtime configuration and platform architecture.

## 2. Create one independent project

```text
my-native-programs/
  CMakeLists.txt
  diagnostic_ea.cpp
  candle_body_indicator.cpp
```

Copy the complete CMake project from
[Building and deploying native programs](../sdk/build.md).
Copy the independent source examples from:

- [Expert Advisor tutorial](../sdk/expert-advisor.md):
  `diagnostic_ea.cpp`.
- [Indicator development](../sdk/indicator-development.md):
  `candle_body_indicator.cpp`.

These examples register different program categories and implement
different callbacks. Do not treat the indicator as an Expert
Advisor or call its calculation entry point without the host's
valid buffer/bridge context.

## 3. Build and install your modules

With the matching SDK environment (Linux/Bash):

```bash
cmake -S . -B build -G Ninja -DCMAKE_BUILD_TYPE=Release \
  -DMARKETFORGE_SDK_ROOT="$MARKETFORGE_SDK_ROOT" \
  -DMARKETFORGE_PROGRAM_ROOT="$MT5_ROOT"
cmake --build build --parallel
cmake --install build --config Release
```

Use the Visual Studio generator and Release configuration documented
in [SDK build](../sdk/build.md) on Windows. The same source project
builds the platform-specific native modules.

Stop any running EA or attached indicator before replacing its file.
Install only into your intended Experts/Indicators workspace.
The installation does not replace the simulator binary.

## 4. Validate and replay the EA

```bash
EA="$MT5_ROOT/Experts/diagnostic_ea.so"
mt5sim-cpp ea check "$EA" --root-dir "$MT5_ROOT"
mt5sim-cpp run --ea "$EA" --root-dir "$MT5_ROOT" \
  --market-data-dir "$MT5_STORE" --market-data-provider dukascopy \
  --symbol EURUSD --timeframe M5 --calendar-mode utc \
  --start 02.07.2025 --end 02.07.2025 \
  --output-dir "$MT5_OUTPUT_ROOT/Backtests/sdk-tutorial-ea"
```

For Windows use the built DLL and command syntax from the SDK and
backtest guides.

The EA logs the first historical tick and submits no orders.
Successful loading without an observed tick does not yet verify
event delivery; the first-tick diagnostic provides that evidence.

## 5. Attach the custom indicator

In the graphical Simulator, display a supported EURUSD M5 chart
with historical data. Open the Indicators navigator and attach
**Candle body** to the chart, following
[Indicator development](../sdk/indicator-development.md).

For a visible bar compare the vertical value with close minus open.
A rising body is positive, a falling body negative and a flat
body zero. It is expressed in price units. During replay check
that the current forming bar updates and that initialization
and removal behave correctly when the chart's context changes.

The EA-only CLI checker is not a standalone indicator executor.
Use the supported indicator tester and SDK checker where appropriate.

## 6. Extend your own application

Choose the next development task:

| Task | Guide |
| --- | --- |
| Expose EA settings | [Inputs and metadata](../sdk/inputs.md) |
| Use completed rates | [Time series and arrays](../sdk/series.md) |
| Read an indicator from an EA | [Indicator handles](../sdk/indicator-handles.md) |
| Port an authorized MQL5 program | [Porting MQL5 to C++](../sdk/porting.md) |
| Implement an inference client | [Vector prediction](../inference/prediction.md) |
| Connect a compatible model to an EA | [EA integration](../inference/integration.md) |
| Debug callbacks and numerical results | [SDK testing](../sdk/testing.md) |

Keep algorithm tests separate from runtime binding tests.
A module that compiles or draws a chart is not necessarily
correct at history boundaries, under reinitialization or during a
complete historical run.

The [Developer Guide](../development/index.md) explains how to
structure your own projects around these public interfaces.
