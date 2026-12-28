# Market Watch and historical replay

<!-- release-review-required -->

> **Draft:** Review against the latest published stable release before publication.

Market Watch lets you browse prepared market data independently of a
Strategy Tester run. It is not a live quote subscription. Downloads and
conversion take place in the [Data Manager](../market-data/data-manager.md)
or Common CLI tools, not in this window.

## Open a historical chart

1. Open **View → Environment** and confirm the Market Data Store directory.
2. Open **View → Market Watch**. Press **Refresh** after preparing new data.
3. Filter the instrument tree by group, symbol or source.
4. Select an actual dataset leaf, not a group.
5. Choose a timeframe and **Start date (UTC)**.
6. Click **Open chart**, or double-click the desired dataset.

| Column/control | Meaning |
| --- | --- |
| Group / Symbol | Classification and dataset identity from the store. |
| First UTC / Last UTC | First and last available UTC coverage dates. |
| Timeframe | Chart series to display. |
| Start date (UTC) | Beginning of the historical tick replay, not necessarily the first bar drawn. |
| Refresh | Reload the catalog and symbol selection. |

The available date range is constrained to the selected dataset's coverage.
When switching datasets the previous selected date is retained if possible,
otherwise it is clamped to the new range. The first selection initially uses
the latest available date. Date, timeframe and replay speed are remembered.

The preview may show completed historical bars before the selected start
date. This is intentional: a chart can display historical warm-up before the
first replay event. It does not mean an EA traded during warm-up.

Only sources with actual tick datasets are selectable. Missing classification
metadata falls back to Unclassified. When an instrument has more than one
source, the tree includes provider branches; canonical names and native
symbols can differ. The exact native/provider identity is retained. The GUI
also polls catalog revisions while idle; manual Refresh is available.

A first and last date do not prove complete coverage between those dates.
Use [Data availability](../market-data/availability.md) for gaps.

## Play the market

| Button | Operation |
| --- | --- |
| Play | Start replay at the selected date, or resume a paused replay. |
| Pause | Pause delivery of further observations. |
| Stop | Stop the replay and its active chart program execution. |
| 1x / 2x / 5x / 10x | Historical time relative to elapsed wall time. |

Watch the replay clock and the newly forming candle. Historical timestamps
can contain long gaps. A higher replay speed compresses elapsed replay time;
it does not manufacture extra ticks. Do not compare this multiplier with
the Tester toolbar's speed fraction, which is relative to simulation
throughput.

If a replay is active, stop it before opening a different dataset or starting
Strategy Tester. Changing the view's timeframe without changing the source
does not change which underlying ticks exist.

## Add a native chart program

Open the Experts navigator and drag an indicator onto the price chart or
the desired indicator pane. Indicators can be attached independently of an
EA. An EA can also be attached to a market chart for simulated historical
execution. When replacing an EA review the confirmation and the new
program's parameters. A chart-timeframe change with an active EA causes
a chart-change deinitialization and reinitialization; this is not just a
change in the visual scale.

The chart program runtime follows the replay clock and exposes its
supported historical series. It is a different workflow from a bounded test
with exported reports. Stop the replay and use Single test for formal
backtest results.

See [Chart and indicators](charts.md) for visual settings and program
removal. See [Backtesting and tick replay](backtesting.md) for the distinction
between visible completed history and a candle currently forming.

## If the instrument tree or chart is empty

- Confirm the indexed directory, not the native Dukascopy archive.
- Refresh the catalog after the previous writer has completed.
- Check dataset tick coverage and instrument classifications.
- Remove any search filter and expand the matching groups.
- Confirm the selected period and candle history exist for the source.

Do not infer that a missing series is a closed trading session. Inspect
the catalog with the [validation tools](../market-data/validation.md).
