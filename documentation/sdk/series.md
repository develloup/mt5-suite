# Time series, quotes and arrays

<!-- release-review-required -->

> **Draft:** Review against the latest published stable release before publication.

A program reads market information from the bound virtual terminal. This
keeps it on the historical simulation clock and the selected source. It
should not seek to future prices by opening the underlying MarketStore
directly during callbacks.

## Current symbol and tick

The common wrapper header provides `_Symbol`, `_Period`, `_Digits` and
`_Point` in the current runtime context; `Symbol()` and `Period()` also
expose the current symbol/period. These names are not available before
runtime binding.

```cpp
#include <mt5sim/mql5/common.hpp>
#include <mt5sim/mql5/symbol.hpp>

bool current_quote(MqlTick& tick) {
    return SymbolInfoTick(_Symbol, tick);
}
```

MqlTick contains timestamp and available price/volume information as
defined by the SDK. Check the Boolean result and field availability;
zero-valued last/volume data must not be interpreted without the data contract.

Use `SymbolInfoInteger`, `SymbolInfoDouble` and `SymbolInfoString` for
supported symbol properties. A requested secondary symbol must be
available in the same simulation's data-provider mappings.

## Read completed bars

Use `CopyRates` with a start position/count, date/count or date range.
The supported overloads include dynamically sized C++ containers.
Position zero means the current (possibly incomplete) bar; start
position one requests the most recent completed bar.

```cpp
#include <mt5sim/mql5/common.hpp>
#include <mt5sim/mql5/series.hpp>
#include <vector>

bool last_two_closed(MqlRates& older, MqlRates& newer) {
    std::vector<MqlRates> rates;
    const int count = CopyRates(_Symbol, _Period, 1, 2, rates);
    if (count != 2)
        return false;
    older = rates[0];
    newer = rates[1];
    return true;
}
```

The returned physical sequence is oldest first. Always check the actual
record count; a partial result is not the requested full window. Do not
dereference data after a failed copy. Pointer overloads require the caller
to provide sufficient writable destination capacity; prefer container
overloads in new C++ code.

Other price-series wrappers include iTime/iOpen/iHigh/iLow/iClose,
bar/count/shift operations and Copy* for supported fields. Use their
actual declared overloads rather than guessing that a terminal overload
has a C++ counterpart. CopyTicks and CopyTicksRange expose supported
tick-range paths using millisecond times, whereas datetime uses seconds.

## C++ dynamic arrays

Use `mt5sim::mql5::MqlArray<T>` from `mql5/mql_array.hpp` for logical MQL
series indexing. It supports contiguous physical storage and an
instance-owned AS_SERIES flag.

```cpp
#include <mt5sim/mql5/array.hpp>
#include <cassert>

void check_indexing() {
    mt5sim::mql5::MqlArray<double> values;
    values.resize(3);
    values.data()[0] = 10.0;
    values.data()[1] = 20.0;
    values.data()[2] = 30.0;
    assert(values[0] == 10.0);
    ArraySetAsSeries(values, true);
    assert(values[0] == 30.0);
    assert(values.data()[0] == 10.0);
}
```

With MqlArray, `operator[]` follows logical indexing; `data()` and
iterators expose physical storage. Setting AS_SERIES does not physically
reverse the array. Legacy std::vector AS_SERIES compatibility uses a
different implementation; do not assume it has the same indexing/storage
contract. Prefer MqlArray for ported dynamic MQL5 arrays.

ArrayGetAsSeries and ArrayIsSeries have different meanings. The latter is
not simply a synonym for logical reverse indexing. Fixed arrays,
multidimensional arrays and ownership-restricted indicator buffers have
separate constraints. See [Indicator development](indicator-development.md).

## Distinguish units and clocks

| Value | Meaning |
| --- | --- |
| MQL-like datetime | Signed 64-bit seconds since epoch under the relevant runtime time interpretation. |
| MqlTick time_msc | Millisecond tick time from the runtime. |
| MarketStore timestamp | UTC Unix milliseconds. |
| Tester start/end | Inclusive calendar dates in the configured server clock. |

Do not silently treat server-visible times as UTC or compare
milliseconds to seconds. Use actual runtime/calendar functions and
verify the meaning of timestamps for the interface you use.
See [Trading calendars](../market-data/calendar.md).

## No-lookahead checklist

- Read completed bars explicitly when the algorithm requires closed candles.
- Allow for forming candles, including higher timeframes.
- Check every returned series count and indicator readiness.
- Prepare enough history for all indicator periods and symbols.
- Confirm source mappings and the calendar.
- In a test, compare values at the same replay instant, not only after
  the final history has been fully loaded.

The Common C++ reader is appropriate for independent offline data
applications. Ordinary EAs should use the supported virtual-terminal
series APIs to preserve the replay visibility contract.
