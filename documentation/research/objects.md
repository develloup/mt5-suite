# MRQL market objects

<!-- release-review-required -->

> **Draft:** Review against the latest published stable release before publication.

Objects supply properties and, for selected objects, event anchors.
A binding creates a configured rolling or derived market object.
It does not create an order, change the input data or execute a strategy.

```bash
mt5-research query capabilities --output capabilities.json
```

The report includes `runtime_available`, `runtime_properties`,
`runtime_events` and separate catalog-only lists for each object.

## Executable objects

| Object | LET parameters | Runtime event |
| --- | --- | --- |
| `Candle` | Direct reference (no binding required) | `completed` |
| `CandleSequence` | `length` required, `pattern` optional | `completed` |
| `CandleSeries` | `period` | None |
| `Trend` | `fast`, `slow`, `method` | `started` |
| `Volatility` | `period`, `regime_lookback` | None |
| `PriceLevel` | `period`, `side` | None |
| `Breakout` | `period` | `completed` |
| `Impulse` | `period` | `completed` |
| `Retracement` | `period`, `retrace_bars`, `method` | `completed` |
| `Session` | `timezone` | `started` |

Choose explicit integer periods for reproducibility. `Trend.method`
supports `sma`, `ema` and `momentum`. `PriceLevel.side` accepts
`high`, `low`, `previous_day_high`, `previous_day_low`.
`Retracement.method` supports `legacy` and `impulse`; `retrace_bars`
is used by the impulse method. Session timezone is an IANA civil-time zone.

## Properties

| Object | Executable properties |
| --- | --- |
| Candle | `open`, `high`, `low`, `close`, `body`, `range`, `upper_wick`, `lower_wick`, `body_ratio`, `close_position`, `direction` |
| CandleSequence | `pattern`, `length`, `net_change`, `range`, `duration`, `efficiency`, `direction`, `consecutive_up`, `consecutive_down`, `total_body`, `max_candle_range`, `min_candle_range`, `volatility` |
| CandleSeries | `highest`, `lowest`, `mean`, `stddev` |
| Trend | `direction`, `strength` |
| Volatility | `value`, `regime` |
| PriceLevel | `price`, `type` |
| Breakout | `direction`, `magnitude`, `level` |
| Impulse | `direction`, `magnitude`, `duration`, `velocity` |
| Retracement | `ratio` |
| Session | `name` |

Candle properties refer to completed bid OHLC. Body is
`abs(close - open)`; range is `high - low`. Body ratio is body
divided by range, close position is `(close - low) / range`.
Both ratios are null when range is zero.

A sequence consists of 1–128 candles. If a pattern is supplied,
it must contain exactly length symbols from U (up), D (down), N
(neutral). Matching windows may overlap. Sequence net change is
last close minus first open; range spans all constituent highs
and lows. Duration is measured in seconds. Use count() to measure
occurrences; the catalog property `occurrences` is not executable.

Rolling series compute high, low, mean and dispersion of the recent
candles. Trend identifies direction/state using the configured method;
`started` marks a new state/direction. Volatility provides a rolling
range measure and regime classification. PriceLevel and Breakout
provide level and basic close-breakout observations, not broker
orders or guarantees of sustained breaks. Impulse is a rolling
movement model rather than a pivot/swing detector. Retracement
measures a pullback according to its chosen method. Session is a
civil-time classification, not a trading-hours or holiday calendar.

```mrql
CONTEXT SYMBOL TESTFX TIMEFRAME M1
    FROM '2025-07-02T00:00:00Z' TO '2025-07-02T00:24:00Z'
    SOURCE synthetic;
LET seq = CandleSequence(length = 3);
SELECT count() AS sequences, mean(seq.net_change) AS net_change
ON seq.completed;
```

For an explicit pattern, add `pattern = 'UDU'` to the binding.
Without a binding, a direct `ON CandleSequence.completed` requires
an explicit pattern filter. A bound sequence length is not a request
to derive new candles from ticks.

## Declarative-only objects

`Event`, `Horizon` and `Trade` are catalog entries, not general-purpose
runtime LET adapters. `Future` is a special virtual expression evaluated
over complete forward horizons. See [events and horizons](events.md).
Use the capability report to check the exact runtime properties and
events available in the installed release.
