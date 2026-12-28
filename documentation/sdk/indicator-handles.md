# Consuming indicators from an EA

<!-- release-review-required -->

> **Draft:** Review against the latest published stable release before publication.

The simulator supports handle-based indicator access through the shared
MQL5 runtime wrappers. A handle identifies an instance/reference to a
calculation block; it is not a pointer to a C++ class in your EA.

## Typical workflow

1. Create a handle during OnInit using an available indicator constructor.
2. Reject invalid handles or initialize a defined fallback path.
3. During replay check BarsCalculated and CopyBuffer.
4. Read only the buffer and position required by the algorithm.
5. Release the handle in OnDeinit and clear the stored identifier.

Example helper for inspecting a moving-average value, not trading on it:

```cpp
#include <mt5sim/mql5/common.hpp>
#include <mt5sim/mql5/constants.hpp>
#include <mt5sim/mql5/indicators.hpp>
#include <mt5sim/mql5/series.hpp>
#include <vector>

namespace {
int ma = INVALID_HANDLE;

bool create_ma() {
    ma = iMA(_Symbol, _Period, 10, 0, MODE_SMA, PRICE_CLOSE);
    return ma != INVALID_HANDLE;
}

bool read_closed_ma(double& value) {
    if (ma == INVALID_HANDLE || BarsCalculated(ma) < 11)
        return false;
    std::vector<double> buffer;
    if (CopyBuffer(ma, 0, 1, 1, buffer) != 1)
        return false;
    if (buffer[0] == EMPTY_VALUE)
        return false;
    value = buffer[0];
    return true;
}

void release_ma() {
    if (ma != INVALID_HANDLE)
        IndicatorRelease(ma);
    ma = INVALID_HANDLE;
}
}
```

Call create_ma only after runtime binding (usually OnInit) and release_ma
during cleanup. The number 10 here is a small example calculation period,
not a strategy parameter recommendation. Indicator readiness must also
respect the actual indicator's warm-up and returned values.

## Handles, buffers and positioning

| API | Meaning |
| --- | --- |
| iMA, iRSI, iATR and other implemented constructors | Create a handle with explicit symbol, period and parameters. |
| IndicatorCreate | Generic supported indicator creation using MqlParam descriptors. |
| BarsCalculated | Number/readiness information for calculated bars. |
| CopyBuffer | Copy a selected output buffer by position/count or supported time selection. |
| IndicatorRelease | Release handle reference according to runtime mode. |

The output buffer index is an indicator-specific contract. Buffer zero is
not always all of an indicator's outputs. A position of zero can include
a forming bar; use one for the prior completed bar when appropriate.
An incomplete copy or EMPTY_VALUE is not a valid new signal.

Handle identity is separate from the underlying calculation block.
A new constructor call creates a handle even if an equivalent calculation
can be shared. Release the handle when no longer needed; other references
can keep a calculation block alive. In tester mode IndicatorRelease has
the MQL-style ignored-release behavior; still clear your own handle variable
during cleanup.

## Native custom indicators

The terminal-style `iCustom` and `IndicatorCreate(IND_CUSTOM)` can resolve
built-in registered custom factories and supported native indicator
modules. Use the expected logical native name/relative location and
positional input order from that indicator's metadata.

Native module resolution is constrained to registered indicator roots (such
as project Indicators and legacy MQL5/Indicators). It checks canonical
paths and rejects traversal outside the roots. Do not use an EX5 filename
expecting it to load an MQL binary.

Important platform distinction: independent Program-ABI custom indicator
instances reached via iCustom use an isolated glibc/Linux loader namespace.
On platforms without that isolation the Program-module route fails
closed instead of sharing the module's globals. This limitation does not
mean that all Windows GUI indicator attachment or built-in indicator
handles are unavailable. The factory path is a distinct implementation.

See [Indicator development](indicator-development.md) for writing the
module. Verify the actual parameter types and returned handle; not all
custom module signatures, applied-price chaining and rendering combinations
are covered by the same runtime tests.

## Multiple timeframes

A higher-timeframe indicator can depend on a forming higher-timeframe
candle even when the EA chart uses M1. Prepare sufficient source history
and check the return value at the exact replay time. Do not simply inspect
a fully populated H1 file after completion and compare it to a value that
was available earlier.

Use the SDK and runtime visibility contracts rather than building a
parallel cache of future data inside the EA.
