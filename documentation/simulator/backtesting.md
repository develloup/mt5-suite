# Backtesting and tick replay

<!-- release-review-required -->

> **Draft:** Review against the latest published stable release before publication.

The simulator uses prepared historical observations and an isolated program
runtime. It is designed to reproduce the chronological progression of a
test, rather than feeding complete future candles to a program.

## Run lifecycle

```mermaid
flowchart TD
    A["Resolve run configuration"] --> B["Load native program and dependencies"]
    B --> C["Pin MarketStore snapshot and resolve calendar"]
    C --> D["Prepare historical series and initialize program"]
    D --> E["Replay historical ticks and update forming candles"]
    E --> F["Process program callbacks and simulated execution"]
    F --> E
    F --> G["Finish or cancel, finalize result"]
```

The precise initialization and callback order depends on supported runtime
events and program type. This is a conceptual view of the workflow, not a
claim that every MQL5 event is implemented.

The data provider pins an immutable store snapshot for a run. Catalog changes
published by an independent writer are not intended to silently replace
the selected history during the simulation. Record the chosen catalog
revision from the CLI diagnostics, since the current report contract does
not include it as a dedicated field.

## Test date range and warm-up

CLI start/end and Tester period use inclusive **broker** dates. Internally,
calendar conversion resolves them into a half-open UTC time interval.
Market Watch Start date is explicitly UTC. See
[Trading calendars](../market-data/calendar.md).

For example, in UTC, 02.07.2025 to 02.07.2025 selects the interval from
midnight July 2 through, but not including, midnight July 3. With a
different broker clock those UTC boundaries would differ. Historical bars
prior to the start may be loaded for warm-up and initialization.

Before the run prepare sufficient prior data:

- Tick history for the selected execution period.
- Candle history for the primary and any required secondary timeframes.
- UTC M1 history for calendar-based aggregation where needed.
- Sufficient history for requested indicator periods and additional symbols.

There is no universal safe number of warm-up days. An indicator requiring
200 D1 bars needs different history from a program using only recent M1.
A program can decline to calculate or trade if required data are absent.

## Time-series visibility

| Point in the replay | Interpretation |
| --- | --- |
| Earlier completed interval | Completed historical candles can be read under the runtime's series contract. |
| Current interval | Bid/ask and forming candles reflect observations delivered so far. |
| Later interval | Complete future OHLC values must not be used as if already observed. |
| Gap in source | No artificial ticks should be inferred from the absence of data. |

The store can contain precomputed candles, but replay forms current candles
from delivered ticks. Secondary timeframe boundaries may differ from
the active chart. Do not assume a stored H1 candle can be exposed in full
at the first M1 tick of that hour.

The runtime updates series and dispatches supported program and trade
events. The EA's requested secondary symbols use their configured sources;
provider mixing within a symbol is not a supported fallback.

## Two notions of speed

The same historical input need not take the same wall-clock duration.
A nonvisual CLI run, unrestricted tester run and a slowed visual run
differ in presentation and throttling. Test performance depends on data
window, history loading, program callbacks, inference and chart rendering.

Do not change the execution delay in an attempt to speed up the computer.
Quote delay is a simulation parameter that changes execution, whereas
visual throttling affects when observations are delivered in wall time.

## Completion, stopping and failure

At normal completion with processed ticks, the simulator attempts to close
remaining positions using the end-of-test behavior and updates the account.
Closed positions need not be exits deliberately requested by the EA.
Check reasons/comments and final state. A cancelled test is different:
normal forced closing is skipped by the backtester. The final result
may be incomplete.

Distinguish:

- A completed run with no trades.
- A completed run with rejected order requests.
- A cancelled, partially processed historical interval.
- A failed run due to program, data, configuration or output error.

Use [Results](results.md) to evaluate the actual order and account evidence.

## For reproducible comparisons

Keep the same program binary, native dependencies, program inputs, catalog
snapshot, source mappings, calendar files, period, account, symbol metadata,
execution settings and seed. Report simulator version and commit. Record
external data read by your program, including any inference model and
its training/feature contract. A profile containing paths is not a copy of
the files at those paths.
