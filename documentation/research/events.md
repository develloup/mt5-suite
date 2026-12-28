# Events, time predicates and horizons

<!-- release-review-required -->

> **Draft:** Review against the latest published stable release before publication.

A query anchor identifies when an observation becomes available.
The runtime supports Candle.completed, CandleSequence.completed and,
through the corresponding object bindings, Trend.started,
Session.started, Breakout.completed, Impulse.completed and
Retracement.completed. A rolling property can be evaluated at the
selected anchor even when it supplies no event itself.

## Time and event relationships

| Predicate | Meaning |
| --- | --- |
| `before('HH:MM')` | UTC event minute before the named time. |
| `after('HH:MM')` | UTC event minute at or after the named time. |
| `during('HH:MM', 'HH:MM')` | Start-inclusive, end-exclusive UTC interval, including overnight intervals. |
| `preceded_by('event', '2m')` | Matching past event in [t-duration, t). |
| `within('event', '2m')` | Same past-event window semantics. |
| `since('event')` | Seconds since strictly preceding event; null if absent. |
| `followed_by('event', '2m')` | Future event in (t, t+duration]; SELECT only, with sufficient horizon. |

Use a quoted event reference such as `'Candle.completed'` or a
configured binding's event. Relations operate on event availability
times, not on bar opening times.

```mrql
CONTEXT SYMBOL TESTFX TIMEFRAME M1
    FROM '2025-07-02T00:00:00Z' TO '2025-07-02T00:24:00Z'
    SOURCE synthetic;
SELECT count() AS n, mean(since('Candle.completed')) AS seconds_since
WHERE during('00:05', '00:20')
  AND preceded_by('Candle.completed', '2m')
ON Candle.completed;
```

## Forward outcome calculation

A horizon must be a positive duration and an integer multiple of
the candle timeframe. For M1, 1m and 3m are valid; 30s is not.
Forward metrics use the anchor bid close as entry reference and
subsequent bid OHLC. They are long-direction price observations.

Let E be the anchor bid close, C the last future close, H the
highest future high, and L the lowest future low.

| Virtual property | Calculation |
| --- | --- |
| `Future.return_bp` | (C / E - 1) × 10,000 |
| `Future.direction` | UP, DOWN or NEUTRAL according to the sign of the return. |
| `Future.mfe_bp` | (H / E - 1) × 10,000 |
| `Future.mae_bp` | (E - L) / E × 10,000 |

Excursions refer to the future candles only, are not clamped to
zero, and do not model execution order within a candle. One basis
point is 0.01 percent of the entry reference price.

```mrql
CONTEXT SYMBOL TESTFX TIMEFRAME M1
    FROM '2025-07-02T00:00:00Z' TO '2025-07-02T00:24:00Z'
    SOURCE synthetic;
SELECT count() AS n, mean(Future.return_bp) AS movement,
       probability(followed_by('Candle.completed', '1m')) AS next_event
ON Candle.completed
HORIZONS 2m, 3m;
```

The event count can exceed a horizon's sample count. Missing future
candles or an incomplete window at the end of the supplied frame
exclude the affected horizon samples. No interpolation or padding
fills a gap.

## Avoid look-ahead

- Use past event relationships and event properties to select
  observations. Use Future and followed_by only for forward aggregates.
- Do not use future information in WHERE or group keys.
- Do not mix future and event properties within one forward aggregate.
- The horizon duration must cover every followed_by window in the query.
- A count() without forward properties is an event count, not the
  horizon sample count. Read each horizon's `samples` for its denominator.
- A favorable price excursion is not a simulated fill. Use the
  [simulator](../simulator/index.md) for execution experiments.

An event's availability time is a necessary causal boundary, not by
itself proof that an entire research design avoids selection bias.
