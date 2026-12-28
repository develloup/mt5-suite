# Native indicator development

<!-- release-review-required -->

> **Draft:** Review against the latest published stable release before publication.

An indicator is a native module with program category INDICATOR,
a calculation callback and a descriptor that defines its buffers and plots.
It normally computes output values rather than submitting trades.

## Buffer and plot metadata

| Structure | Purpose |
| --- | --- |
| Mt5SimIndicatorDescriptor | Chart or separate window, buffer count and plot count. |
| Mt5SimIndicatorBufferInfo | Buffer name and DATA, COLOR_INDEX or CALCULATIONS role. |
| Mt5SimIndicatorPlotInfo | Draw type, buffer index/count, draw begin, width and palette. |
| Mt5SimIndicatorCalculateEvent | Chronological input bars, price series, rates_total, prev_calculated, begin and bridge context. |

Export the read-only `mt5sim_indicator_descriptor` symbol separately from
the Program API. A plot must refer to valid registered buffers. Calculation
buffers that are only internal scratch storage do not need visible plots.
The descriptor palette uses explicit RGB values.

The preferred porting interface uses
`mt5sim::mql5::OnCalculateBridge<&function>` with the original short or full
MQL5-style calculation signature expressed in C++ MqlArray types.
The legacy direct buffer-view calculation callback remains present for
compatible modules; the supplied SDK's minimal close-price example uses it.

## Tutorial: candle_body_indicator.cpp

The following independent indicator computes **close minus open** for each
visible candle. The output is a signed price difference shown in a separate
window. It neither predicts prices nor sends trade orders.

Add it to the [CMake project](build.md).

```cpp
#include <mt5sim/program_api.h>
#include <mt5sim/mql5/runtime.hpp>
#include <mt5sim/mql5/constants.hpp>
#include <mt5sim/mql5/custom_indicators.hpp>
#include <mt5sim/mql5/on_calculate.hpp>

namespace {
using mt5sim::mql5::MqlArray;
MqlArray<double> body;

const char* name() { return "Candle body"; }
const char* version() { return "1.0"; }

void bind_runtime(const Mt5SimRuntimeApi* api) {
    mt5sim::mql5::set_runtime(api);
}

int32_t on_init() {
    try {
        if (!SetIndexBuffer(0, body, INDICATOR_DATA))
            return INIT_FAILED;
        ArraySetAsSeries(body, false);
        return INIT_SUCCEEDED;
    } catch (...) {
        return INIT_FAILED;
    }
}

void on_deinit(int32_t) {}

int calculate(int rates_total, int prev_calculated,
              const MqlArray<datetime>&,
              const MqlArray<double>& open,
              const MqlArray<double>&,
              const MqlArray<double>&,
              const MqlArray<double>& close,
              const MqlArray<std::int64_t>&,
              const MqlArray<std::int64_t>&,
              const MqlArray<int>&) {
    if (rates_total <= 0 ||
        body.size() < static_cast<size_t>(rates_total))
        return 0;
    const int start =
        prev_calculated > 0 && prev_calculated <= rates_total
        ? prev_calculated - 1 : 0;
    for (int i = start; i < rates_total; ++i)
        body[i] = close[i] - open[i];
    return rates_total;
}

using Bridge = mt5sim::mql5::OnCalculateBridge<&calculate>;
Bridge bridge;

int32_t on_calculate(const Mt5SimIndicatorCalculateEvent* event) {
    try {
        return Bridge::invoke(event);
    } catch (...) {
        return 0;
    }
}

constexpr Mt5SimIndicatorBufferInfo buffers[] = {
    {"Body", MT5SIM_INDICATOR_BUFFER_DATA}
};
constexpr Mt5SimIndicatorPlotInfo plots[] = {
    {"Body", MT5SIM_DRAW_HISTOGRAM, 0, 1, 0, 1, 1, {0x336699}, 1}
};
}

extern "C" MT5SIM_PROGRAM_EXPORT
const Mt5SimIndicatorDescriptor mt5sim_indicator_descriptor{
    MT5SIM_INDICATOR_SEPARATE_WINDOW, 1, buffers, 1, plots
};

extern "C" MT5SIM_PROGRAM_EXPORT
const Mt5SimProgramApi* mt5sim_get_program_api() {
    static const Mt5SimProgramApi api{
        .runtime_api_version = MT5SIM_RUNTIME_API_VERSION,
        .name = name,
        .version = version,
        .set_runtime = bind_runtime,
        .on_init = on_init,
        .on_deinit = on_deinit,
        .program_type = MT5SIM_PROGRAM_INDICATOR,
        .on_calculate_v40 = on_calculate,
        .calculate_context = &bridge
    };
    return &api;
}
```

The example uses a bound MqlArray output buffer. The host controls its
size through the registered buffer operations; the module computes values
but does not resize the bound array itself. Keep both the array and the
bridge alive throughout the instance's lifetime.

## Calculation contract

The full-form bridge adapts the host's chronological candle transport to
MqlArray inputs. The short form receives rates_total, prev_calculated,
begin and the applied-price array. The arrays presented to the calculation
keep their indexing configuration across calls. Set direction explicitly
when the algorithm requires a particular indexing convention.

For the tutorial:

- First calculation (prev_calculated = 0): compute every available body.
- Same number of visible bars: recalculate the last bar because it may
  have changed.
- A new bar: recalculate the previous last bar and the new bar.
- Reset/invalid prior count: calculate from the beginning.

A different algorithm may need a longer recalculation window, historical
repainting or chained history invalidation. Do not use this one-bar
incremental rule indiscriminately for all indicators.

`SetIndexBuffer` registers the array with host resize/data callbacks
rather than exposing the container's C++ layout. Use
`INDICATOR_DATA`, `INDICATOR_COLOR_INDEX` or `INDICATOR_CALCULATIONS` for
the intended role. Do not move/destroy a registered buffer while the host
may call its binding. Use EMPTY_VALUE or the configured empty-value
convention for unavailable outputs; zero can be a valid calculation.

The [Native indicator catalog](indicator-catalog.md) lists the producer
modules for exploring the available examples.

## Test in the graphical simulator

1. Build, install and stop any previous loaded copy of the module.
2. Open Market Watch at a historical date and display a supported chart.
3. Open Experts → Indicators. Drag Candle body onto the chart.
4. Review the plot and start playback. Compare a forming bar's body with
   its visible close minus open.
5. Pause/resume; change dates/timeframe in a new replay and verify
   reinitialization. Remove the indicator and confirm the pane/plot state.

Alternatively run it through Indicator mode in Strategy Tester. The EA-only
CLI inspection/run path is not a stand-alone indicator executor.

Test numerical results independently for simple synthetic candle data
before relying on visual inspection. See [Testing and debugging](testing.md).
