# Supported native candle features

The native feature engine implements a selected subset of
Common-Py feature factories. It does not translate arbitrary
Python feature definitions, call Python or reconstruct missing
tick/ask information from bid candles.

## Supported factory inventory

| Factory | Parameters | Output / history |
| --- | --- | --- |
| feature.momentum | period (required), source (close default) | Current value minus value period rows ago; source history plus period. |
| feature.directional_efficiency | period (required), source (close default) | Absolute net movement divided by path length, unavailable for zero path; source history plus period. |
| feature.atr | period (default 14), price_side (bid only) | Mean true range over period bars, first TR high minus low. |
| feature.unary | source, operation (abs, sign, negate) | Transform of an already available value, inherits source history. |
| feature.ratio | numerator, denominator | Ratio, unavailable for zero denominator; maximum dependency history. |
| feature.rolling_percentile_rank | period, source, min_periods (period default), positive_only (false default) | Fraction of valid eligible observations in the window less than or equal to current value; source history plus period minus one. |
| feature.session_flag | timezone, start_time, end_time | Civil-time flag for candle opening, start inclusive and end exclusive, supports overnight windows. |

For percentile rank, min_periods must be between 1 and period.
With positive_only, only positive finite values participate.
An unavailable current value cannot produce a finite rank.
The history estimate uses the full period even if min_periods
is lower.

The time flag uses an explicit IANA zone with valid HH:MM start
and end. It does not accept Python's named-session shortcut
and is not an exchange calendar. It converts the candle's
UTC **opening** timestamp, not its completion time or host
local time.

## Definition construction

The candle loader reads definitions.schema_version (integer 2),
market.symbol, market.timeframe and features.items. Feature
items have id, factory, optional params and optional emit.
Only previously defined dependencies or the base columns
open, high, low, close and bid_open/bid_high/bid_low/bid_close
are available.

Example independent feature list (not a model configuration):

```json
[
  {
    "id": "change",
    "factory": "feature.momentum",
    "params": {"period": 3, "source": "bid_close"},
    "emit": false
  },
  {
    "id": "absolute_change",
    "factory": "feature.unary",
    "params": {"source": "change", "operation": "abs"}
  }
]
```

Intermediate items with emit false are still computed, but
cannot appear in metadata.features. In this example the
emitted absolute_change has a history requirement of four
candles. Metadata order determines actual model input order;
it need not match item order.

Each implemented feature emits one scalar using its ID.
Definitions are validated strictly: no forward dependency,
duplicate IDs, reserved base-name collision, unknown factory
or unsupported parameter. Feature items are limited to 4096,
configured history to 100000 bars and the definitions file to
4 MiB. The native loader may reject a larger or richer valid
Python definition.

## Unsupported input and processing

Python-only features such as EMA, RSI, categorical/time
encodings, multi-output Bollinger features, spread and
tick-intensity are not implemented in the candle engine here.
Use the [Python factory inventory](../machine-learning/feature-reference.md)
to distinguish training options from native capability.

Nonempty fitted preprocessing state, ask-based or tick-dependent
feature sources, and arbitrary sequence construction are not
supported by this native candle path. Do not substitute similar
feature calculations or rewrite metadata to bypass errors.
Use the vector interface with an independently verified
feature contract if the model backend itself supports the
prepared input.

Validate native/Python numeric parity with identical bootstrap
data before relying on model output.
