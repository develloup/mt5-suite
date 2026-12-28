# Trading calendars and timeframes

<!-- release-review-required -->

> **Draft:** Review against the latest published stable release before publication.

The timestamp of a tick identifies an instant. A candle additionally depends
on how time is divided into intervals. The Suite keeps historical storage
in UTC and applies the appropriate calendar when a consumer needs
broker-aligned time.

## Ticks and candles

| Observation | Meaning |
| --- | --- |
| Tick | A timestamped market quote or observation; usually bid and ask, with optional fields such as volumes. |
| Candle | Aggregate of tick observations for a timeframe bucket, identified by its opening timestamp. |
| Timeframe | Interval specification such as M1 (one minute) or H1 (one hour). |
| Spread | Difference between the ask and bid at a tick. |

MarketStore preserves separate bid and ask observations rather than implying
one universal price. Its candle records contain bid and ask OHLC values,
spread statistics and tick direction/count information. The actual field
availability and source data govern the interpretation of these values.

A candle is not automatically produced for every possible timeframe boundary.
The tick aggregation requires at least two valid observations in a bucket.
Empty or sparse periods must not be interpreted as invented zero-price
candles. A complete synchronization state and the number of candle rows
are different things.

## Supported timeframes

| Group | Codes |
| --- | --- |
| Minutes | M1, M2, M3, M4, M5, M6, M10, M12, M15, M20, M30 |
| Hours | H1, H2, H3, H4, H6, H8, H12 |
| Calendar periods | D1, W1, MN1 |

The MarketStore conversion default is `M1,M5,M15,M30,H1,H4,D1`.
Specify a comma-separated selection or `all` to include additional series.
M1 is particularly relevant to consumer-side calendar aggregation. M30,
weekly and monthly series have their own storage and synchronization rules.

## UTC storage versus broker calendar

MarketStore tick timestamps and stored candle opening times are Unix UTC
milliseconds. The supplied indexed conversion uses UTC-boundary candles.
The consumer can obtain calendar-aligned candle views using the stored
UTC M1 data and a calendar implementation.

For example, 00:00 in a fixed UTC+02:00 broker calendar corresponds to
22:00 UTC on the preceding day. Consequently a daily candle aligned to
broker midnight cannot be obtained by merely relabeling the UTC daily
candle. Its constituent observations may be different.

```mermaid
flowchart LR
    UTC["UTC observations / M1 candles"] --> Bound["Choose calendar boundaries"]
    Bound --> Aggregate["Aggregate matching intervals"]
    Aggregate --> Broker["Calendar-aligned candle"]
```

Distinguish these three concepts:

- Acquisition availability: expected whole UTC days in the provider archive.
- Candle calendar: opening/closing boundaries used for aggregation.
- Server wall-clock time: the clock interpretation used by a particular broker
  or simulation configuration.

## Calendar modes

| Mode | Basis | Typical use |
| --- | --- | --- |
| `utc` | UTC clock and boundaries | Neutral uniform historical storage and simulation. |
| `timezone` | IANA timezone such as Europe/Berlin | Local-calendar boundaries including daylight-saving changes. |
| `fixed-offset` | Explicit fixed number of minutes from UTC | A constant server offset without DST. |
| `mt5-boundaries` | Exported actual MetaTrader bar openings | Align to observed terminal bar boundaries when available. |

These modes are exposed by the simulator and standalone candle
conversion interfaces. Select the exact released consumer options.
`mt5-convert update` does **not** accept broker calendar options; the
prepared store remains UTC based.

A timezone day can be shorter or longer than 24 hours during a
daylight-saving transition; a fixed-offset mode cannot model those changes.
When comparing a repeated local wall-clock hour, the two distinct UTC
intervals must remain distinguishable. Use actual timezone rules instead of
manually shifting timestamps by an assumed constant.

The store reader uses half-open UTC ranges, `[start, end)`. Downloader
date ranges refer to inclusive UTC dates. Simulator CLI start/end dates use
DD.MM.YYYY and the configured calendar; the end date is inclusive as a
calendar date. These interfaces intentionally use different representations.

## Export actual MetaTrader boundaries

In a compatible MetaTrader Python/terminal environment, the standalone
command can export bar-open timestamps for selected symbols and timeframes.

```bat
mt5-export-bar-boundaries --symbols EURUSD ^
  --start-year 2025 --end-year 2025 ^
  --timeframes M5,H1,D1 ^
  --out-dir "%MT5_ROOT%\BarBoundaries" --output-format parquet
```

CSV is also supported. Use the actual provider symbol and export the
required years and timeframes; an unrelated instrument's calendar is not
a valid substitute. The resulting boundary files can be used by compatible
calendar-aware consumers, including the standalone candle converter with
`--calendar-mode mt5-boundaries` and `--boundary-dir`.

See the [standalone converter options](standalone.md) and
[Trading Simulator](../simulator/index.md).

## Calendar parity checklist

- Same provider and native symbol identity.
- Same time zone or explicit boundary files.
- Same UTC window, timeframe and candle definition.
- Required complete source ticks and UTC M1 partitions.
- No assumed data on excluded dates or unresolved missing intervals.

A structurally valid store is not by itself proof of terminal candle
parity. Use the [comparison tools](validation.md) for controlled checks.
