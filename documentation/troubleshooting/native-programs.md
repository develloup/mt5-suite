# Diagnosing your own EAs and indicators

This page concerns programs you create with the released SDK. It does not require the Suite's internal build or release infrastructure.

## Build, load and run are separate boundaries

| Boundary | Typical failure | Evidence |
| --- | --- | --- |
| Compilation | Missing header, unsupported type or function | First compiler diagnostic, exact header and SDK version |
| Linking | Unresolved symbols or incompatible target | Linker diagnostic, target platform and dependency declaration |
| Loading | Wrong ABI, architecture, program type, missing library | EA check or GUI module diagnostics |
| Initialization | Invalid input, failed history/indicator/model initialization | Program initialization status and initial log |
| Event execution | No callback or incorrect state transition | Minimal event trace with UTC timestamps |
| Deinitialization | Incomplete cleanup or partial result | Final logs and host return/report status |

Follow [native application development](../development/native.md) and [SDK build](../sdk/build.md) to create a compatible user module. A successful build alone does not establish that the module exports the correct entry points or works with the installed host.

## Compile/porting errors

When porting an MQL5 program, identify the requested SDK type/function in the [SDK API](../sdk/api.md), [standard library](../sdk/standard-library.md) or [indicator catalogue](../sdk/indicator-catalog.md). Do not invent a successful dummy return value for a missing function; it may convert a compile error into wrong trading behavior.

- Check includes and the public SDK's installed headers; avoid a development checkout earlier in the include search path.
- Rebuild your program with the matching compatible toolchain and dependency paths.
- Keep C++ ownership, array indexing, datetime and MQL-style event semantics explicit.
- For unsupported APIs, isolate the usage and determine a supported alternative from [porting guidance](../sdk/porting.md).

## A module cannot be found or loaded

Use the appropriate user Experts/Indicators directory or explicit configured path. Linux .so and Windows .dll are platform-specific, not interchangeable with .ex5.

For an EA, inspect with `mt5sim-cpp ea info` and `mt5sim-cpp ea check`. The CLI EA command is not an indicator inspection command. For an indicator, use the actual indicator path and test through the GUI/indicator host workflow.

If the module exists, inspect its transitive dependencies and architecture as in [installation diagnostics](installation.md). Make sure the simulator SDK ABI and the separate native inference ABI are not confused.

## Initialization or trading conditions

Add bounded diagnostics in your own program: selected symbol/timeframe, declared inputs, helper/handle initialization result and first event timestamp. Check errors at the point where they occur rather than logging an unrelated later value.

| Symptom | Focus |
| --- | --- |
| Symbol guard rejects test | Compare effective simulator symbol and program expectations; canonical aliases may differ |
| Wrong parameter applied | Exact name, type, preset and explicit overrides |
| Invalid indicator handle | Supported factory and arguments; check return status from creation |
| Indicator handle exists but values unavailable | Bars/history readiness, requested buffer, copy count and last error |
| EA enters no orders | Trace signal → gating → request → result |
| Handles or state leak across tests | Deinitialization, reset, ownership; repeat the same test from a fresh run |

Do not silence initialization failures merely to let the simulation continue.

## Indicator has no plot or incorrect values

Check [indicator development](../sdk/indicator-development.md), [indicator handles](../sdk/indicator-handles.md), [time-series access](../sdk/series.md) and [charts](../simulator/charts.md).

1. Confirm a known input series, available bars, requested timeframe and index orientation.
2. Verify declared buffers, binding and plots. An apparently empty plot may contain intentionally missing values.
3. Test the first calculation, the next bar and a history reset separately. Check previous-calculation state and what portion is recomputed.
4. Compare a few numeric output values to independently calculated values before comparing visual plots.
5. For a dependent indicator, verify that its result is ready and the copied buffer contains the expected number of observations.

Avoid reading the current candle as final if your algorithm requires completed candles.

## Create a smaller reproducer

Keep one initialization path, one meaningful callback and one output observation. Use a neutral independently authored test strategy and fixed inputs. Add dependency or inference calls only after the simple host interaction works.

For testing user code, see [SDK testing](../sdk/testing.md) and [application testing](../development/testing.md). For a model-specific failure start with [inference diagnostics](inference.md) before embedding the model inside an EA.
