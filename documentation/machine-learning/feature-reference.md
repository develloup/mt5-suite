# Feature factory reference

The following factory identifiers are registered by Common-Py in
v1.1.0. Use the prefix `feature.` exactly as shown in the YAML.
Period parameters refer to observation rows unless stated otherwise.
Factory-specific settings are not a general indicator language.

## Prices, momentum and volatility

| Factory suffix | Main parameters | Result |
| --- | --- | --- |
| `return` | period, source, log | Fractional or logarithmic historical return. |
| `ema` | period, source | Exponential moving average. |
| `momentum` | period, source | Price difference across the previous period. |
| `rsi` | period, source | Relative Strength Index. |
| `atr` | period, price_side | Average true range. |
| `true_range` | price_side | True range. |
| `bollinger` | period, stddev, source | Bollinger-band components. |
| `bollinger_component` | period, stddev, source, component | Selected Bollinger component. |
| `realized_volatility` | period, source | Rolling return volatility. |
| `directional_efficiency` | period, source | Net movement relative to path length. |

A default source of close resolves to a bid price in a canonical
candle input. Price-side parameters distinguish bid and ask
when the required data is present.

## Candle geometry, statistics and composition

| Factory suffix | Main parameters | Result |
| --- | --- | --- |
| `candle_structure` | component, side | Selected candle geometry. |
| `body_direction_ratio` | period, side | Rolling candle body-direction ratio. |
| `range_tightness` | period, side | Range tightness statistic. |
| `range_position` | period, component, side | Position relative to a rolling range. |
| `rolling_stat` | period, stat, source | Selected rolling statistic. |
| `rolling_percentile_rank` | period, source, min_periods, positive_only | Rolling percentile rank. |
| `trend_slope` | period, source | Rolling trend slope. |
| `distribution` | period, kind, source | Selected rolling distribution statistic. |
| `unary` | source, operation | Unary transform of one input column. |
| `ratio` | numerator, denominator | Ratio of source columns. |

The `source`, `numerator` and `denominator` fields can refer to
earlier generated columns. These are useful for constructing
nested calculations without a separate file per intermediate.
For supported values of kind, component, stat or operation,
see the parameter table below; parameters are checked by the factory and, for certain options,
by the computation itself.

## Activity, spread and time

| Factory suffix | Main parameters | Result |
| --- | --- | --- |
| `tick_direction` | period, source | Rolling direction statistic. |
| `tick_intensity` | period | Rolling activity statistic based on candle tick counts. |
| `tick_count_change` | none | Change in candle tick activity. |
| `spread` | mode, period, source | Spread-derived measurement. |
| `time_component` | component | UTC calendar/time component. |
| `cyclic_time` | component | Cyclic time encoding. |
| `session_flag` | session or timezone/start_time/end_time | Session flag. |
| `session` | Same as session_flag | Alias for session flag. |
| `time_delta` | unit | Time difference between candle timestamps. |
| `market_gap` | expected_minutes | Indicates a gap relative to expected cadence. |
| `gap_multiple` | expected_minutes | Gap magnitude relative to expected cadence. |

These functions describe the input observations. Session or clock
features are not a guarantee of market availability. Consult the
[data calendars](../market-data/calendar.md) separately, particularly
when candles span holidays, missing data or broker-time changes.

## Supported parameter choices

| Factory | Parameter | Values |
| --- | --- | --- |
| candle_structure | component | body, range (candle_range), upper_wick, lower_wick, body_ratio, upper_wick_ratio, lower_wick_ratio, wick_ratio, pressure |
| bollinger_component | component | upper, lower, width, width_norm, position (pos) |
| rolling_stat | stat | mean, std |
| unary | operation | abs, sign, negate |
| distribution | kind | entropy, kurtosis, skew, up_down_ratio |
| range_position | component | position, distance_to_high, distance_to_low |
| spread | mode | vol (volatility), mean_norm, range_norm, change, mean, range |
| time_component | component | hour, minute, day_of_week, day_of_month, month |
| cyclic_time | component | hour_sin, hour_cos, time_sin, time_cos, day_of_week_sin, day_of_week_cos |
| session_flag | session | asia, london, ny (new_york), london_ny (london_ny_overlap); alternatively configure an explicit civil-time window |
| time_delta | unit | seconds, minutes, hours |

Check each feature's warm-up, behavior on zero denominators
and unit conventions. In particular, do not assume candle
geometry or excursion sign conventions match those in MRQL.

## Inspect available factory keys from Python

```python
from mt5_trading_common.features.defaults import create_default_registry
from mt5_trading_common.labels.defaults import create_default_registry as labels

registry = create_default_registry()
print(registry.ids())
print(labels().ids())
print(registry.contract("feature.ema").to_dict())
```

The calculation factory and registry provide the implementation
boundary; this inventory is not an exhaustive enumeration of all
parameter combinations. Choose features independently for your
experiment, record their exact order and compare output values
against the corresponding runtime implementation before deployment.
