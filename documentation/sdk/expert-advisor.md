# Expert Advisor tutorial

<!-- release-review-required -->

> **Draft:** Review against the latest published stable release before publication.

An Expert Advisor is a native program whose event table is registered with
the simulator. Start with a module that performs no trading and logs the
first visible historical tick. This isolates loading, runtime binding and
event delivery from order execution.

## Source: diagnostic_ea.cpp

Create the following file in the independent
[CMake project](build.md).

```cpp
#include <mt5sim/program_api.h>
#include <mt5sim/mql5/runtime.hpp>
#include <mt5sim/mql5/common.hpp>
#include <mt5sim/mql5/constants.hpp>
#include <mt5sim/mql5/symbol.hpp>
#include <cstdio>

namespace {
bool logged = false;

const char* name() { return "Diagnostic EA"; }
const char* version() { return "1.0"; }

void bind_runtime(const Mt5SimRuntimeApi* api) {
    mt5sim::mql5::set_runtime(api);
}

int32_t on_init() {
    logged = false;
    return INIT_SUCCEEDED;
}

void on_tick() {
    if (logged)
        return;
    try {
        MqlTick tick{};
        if (!SymbolInfoTick(_Symbol, tick))
            return;
        Print("First tick ", _Symbol, " time_msc=", tick.time_msc,
              " bid=", tick.bid, " ask=", tick.ask);
        logged = true;
    } catch (...) {
        // Do not let a C++ exception cross a module callback.
        std::fputs("Diagnostic EA: tick callback failed\n", stderr);
        logged = true; // avoid repeating the same diagnostic every tick
    }
}

void on_deinit(int32_t) {
    logged = false;
}
}

extern "C" MT5SIM_PROGRAM_EXPORT
const Mt5SimProgramApi* mt5sim_get_program_api() {
    static const Mt5SimProgramApi api{
        .runtime_api_version = MT5SIM_RUNTIME_API_VERSION,
        .name = name,
        .version = version,
        .set_runtime = bind_runtime,
        .on_init = on_init,
        .on_deinit = on_deinit,
        .on_tick = on_tick,
        .program_type = MT5SIM_PROGRAM_EXPERT_ADVISOR
    };
    return &api;
}
```

This example uses the chart's current symbol, not a hard-coded
instrument. It logs one observation per initialization; no order request
is made. Production programs should record initialization/callback failures
through a suitable diagnostic path and use bounded cleanup rather than
silently suppressing unexpected errors.

## What the module exports

- A C-linkage `mt5sim_get_program_api` function with platform export
  decoration.
- The runtime ABI version from the matching header.
- Stable program name and version strings.
- The callback that binds the host-provided runtime.
- Required EA callbacks: initialization, tick and deinitialization.
- The Expert Advisor category.

The callback table and name/version strings outlive the calls that refer
to them. Do not return an address of a local stack object.

The host binds the runtime and applies any declared input values before
using the program. OnInit initializes program state; OnTick observes
the current simulation. OnDeinit releases resources and resets any
instance state needed for the next initialization.

## Build and run

Use the build/install commands in [Building and deploying programs](build.md).
Assuming prepared EURUSD data, run in Bash:

```bash
EA="$MT5_ROOT/Experts/diagnostic_ea.so"
mt5sim-cpp ea info "$EA" --root-dir "$MT5_ROOT"
mt5sim-cpp ea check "$EA" --root-dir "$MT5_ROOT"

mt5sim-cpp run --ea "$EA" --root-dir "$MT5_ROOT" \
  --market-data-dir "$MT5_STORE" --market-data-provider dukascopy \
  --symbol EURUSD --timeframe M5 --calendar-mode utc \
  --start 02.07.2025 --end 02.07.2025 \
  --output-dir "$MT5_OUTPUT_ROOT/Backtests/diagnostic-ea"
```

For the GUI select Diagnostic EA in Strategy Tester, choose Single test and
the same input dataset, dates and calendar. The expected behavior is a
successful initialization and a first-tick diagnostic once ticks arrive.
The report should contain no EA-generated trades. Do not prescribe an exact
first tick without checking the actual store.

If loading succeeds but no message appears, verify data coverage,
logger output and execution state. An EA check does not invoke its normal
historical OnTick logic.

## Extend in controlled steps

After this example works, add one behavior at a time:

1. Declare input metadata and validate values.
2. Read completed candles rather than assuming a forming candle is final.
3. Allocate indicator handles in OnInit and check readiness during replay.
4. Keep business logic/testable calculations separate from callback glue.
5. Only then add simulated trade requests with explicit error and result handling.

See [Inputs and metadata](inputs.md), [Time series and arrays](series.md)
and [Trading and account APIs](trading.md).
