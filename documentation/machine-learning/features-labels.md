# Features and labels

A feature is information available to a prediction at the observation
time. A label measures an outcome to be learned during training.
The generators are separate commands so that future outcomes never
need to enter the inference input.

## Candle input contract

The standalone generators accept CSV, Parquet (`.parquet` or `.pq`)
or the supported candle binary format (`.bin`). Use a `time` column
containing unambiguous UTC timestamps and the fields required by the
selected factories. Typical fields are bid_open, bid_high, bid_low,
bid_close and corresponding ask prices; activity features may
require tick counts. Do not fabricate unavailable ask or tick data.

Each row represents one candle, not an individual tick. Candle
timestamps identify openings, but a completed candle's OHLC is
available only after its close. Align downstream prediction and
signal availability with the end of the bar.

```bash
mt5-generate-features --input candles.csv --config features.yaml --output features.csv
mt5-generate-labels --input candles.csv --config labels.yaml --output labels.csv
```

Use the [first experiment](workflow.md) for all these input files.
The YAML specifies a list of items, each with a unique `id`, a
registered `factory` and optional `params`. Feature items also accept
`emit` (default true). Every item is evaluated in list order.
A feature with `emit: false` remains available to subsequent
features in the working frame without being emitted in the output.

## Composition and output names

Single-output features and labels use the configured ID as
the output column name. Multiple outputs use `id.component`.
Avoid IDs that collide with candle columns or other output names.
A subsequent feature can use the exact column name of an earlier
feature. Keep dependency order explicit.

For example, the following independent feature specification
uses an intermediate rolling statistic:

```yaml
items:
  - id: intermediate_ema
    factory: feature.ema
    emit: false
    params: {period: 4, source: bid_close}
  - id: relative_level
    factory: feature.ratio
    params:
      numerator: bid_close
      denominator: intermediate_ema
```

The output contains `time` and `relative_level`. The usual feature
source names `open`, `high`, `low`, `close` refer to bid OHLC when
those exact column names are not already present. Explicit bid/ask
columns avoid ambiguity; `mid_close` and equivalent mid sources
require both bid and ask values.

See [feature reference](feature-reference.md) for the factory
inventory.

## Forward label families

| Factory | Outcome and principal parameters |
| --- | --- |
| `label.future_direction` | Direction classes -1, 0, +1; `horizon`, `source`, nonnegative fractional-return `threshold`. |
| `label.future_return` | Forward return; `horizon`, `source`, `normalize` (none, return, atr), `atr_period`, `atr_side`. |
| `label.trend_outcome` | Trend-direction-relative future outcomes; `direction_lookback`, `atr_period`, `source`, `price_side` and horizon. |
| `label.mfe` | Forward favorable excursion normalized by ATR; `horizon`, `atr_period`. |
| `label.mae` | Forward adverse excursion normalized by ATR; `horizon`, `atr_period`. |

Use positive `horizon` in candle rows, or supply `timeframe` and
`forward_minutes` (which must be divisible by the timeframe).
Do not specify both horizon and forward_minutes. A converted
duration still selects by row offset. Verify timestamp continuity
where the research question requires a fixed elapsed interval.

For future_return, `normalize: none` is a price change,
`return` a fractional return, and `atr` divides by current ATR.
The result is not automatically in basis points. The MFE label
uses a nonnegative future high excursion from current bid close;
MAE uses a nonpositive future low excursion from the same reference.
Both normalize by current ATR. This MAE sign differs from the
MRQL entry-minus-low convention. Future_direction
uses a symmetric dead zone around zero; no future observation
means an unavailable label, not a neutral class.

```yaml
items:
  - id: sample_direction
    factory: label.future_direction
    params:
      timeframe: M1
      forward_minutes: 2
      threshold: 0.0001
      source: bid_close
```

Warm-up rows and unavailable outcomes are represented by missing
values. Do not replace missing future targets with zero.
The individual label calculation uses the ordered candle frame;
it does not automatically purge train/test boundaries or enforce
the MRQL executor's strict contiguous forward-window checks.

## Practical validation

- Retain the original candle file and its source/revision separately.
- Check time uniqueness, chronological order and required input fields.
- Compare hand-calculated values against a few emitted rows.
- Never configure a target column as a predictor input.
- Check that feature computations are causal and not influenced by
  later candles, then test split boundaries and preprocessing state.
