# Expressions and grouped statistics

<!-- release-review-required -->

> **Draft:** Review against the latest published stable release before publication.

SELECT expressions must be supported aggregate functions.
WHERE is evaluated per event, while aggregate filtering operates on
grouped results.

## Aggregates

| Function | Meaning |
| --- | --- |
| `count()` | Number of selected events. |
| `probability(predicate)` | Fraction true among non-null evaluated values, 0 to 1. |
| `mean(x)`, `avg(x)` | Arithmetic mean. |
| `median(x)` | Median. |
| `stddev(x)` | Population standard deviation. |
| `min(x)`, `max(x)` | Extremes. |
| `quantile(x, p)` | Quantile with constant p from 0 to 1. |
| `correlation(x, y)` | Pearson correlation using valid pairs; null if insufficient variation. |

Except count, aggregates return null when no usable values exist.
A null statistic is not a zero measurement. Check event and sample
counts, particularly during warm-up or with sparse data.

Predicates support comparisons, `AND`, `OR`, `NOT`, the inclusive
`BETWEEN` operator, `IN (...)`, and `IS NULL` / `IS NOT NULL`.
Functions `between`, `in`, `is_null` and `is_not_null` are
the corresponding predicate forms. The semantic analyzer checks
argument types. Use parentheses for compound conditions.

```mrql
CONTEXT SYMBOL TESTFX TIMEFRAME M1
    FROM '2025-07-02T00:00:00Z' TO '2025-07-02T00:24:00Z'
    SOURCE synthetic;
SELECT count() AS n, median(Candle.range) AS median_range,
       quantile(Candle.body_ratio, 0.75) AS body_q75,
       probability(Candle.direction = UP) AS up_fraction
WHERE Candle.body_ratio IS NOT NULL
ON Candle.completed;
```

## Group event data

Group keys must be event properties, not future outcomes. This example
compares synthetic candle directions, retaining groups with at least
two events. Save it as `groups.mrql` if using the tutorial store.

```mrql
CONTEXT SYMBOL TESTFX TIMEFRAME M1
    FROM '2025-07-02T00:00:00Z' TO '2025-07-02T00:24:00Z'
    SOURCE synthetic;
SELECT count() AS n, mean(Candle.range) AS avg_range
ON Candle.completed
GROUP BY Candle.direction
HAVING n >= 2
ORDER BY n DESC
LIMIT 3;
```

Each result row has `group_0` (the first key), `events`, `metrics`
and `horizons`. Further keys are numbered in query order.
HAVING and ORDER BY reference SELECT aliases (or supported result
fields). Group filtering and limit do not redefine the overall
event count and aggregate statistics returned at the top level.

To order by a forward metric, specify the horizon that controls
the ordering:

```mrql
CONTEXT SYMBOL TESTFX TIMEFRAME M1
    FROM '2025-07-02T00:00:00Z' TO '2025-07-02T00:24:00Z'
    SOURCE synthetic;
SELECT count() AS n, mean(Future.return_bp) AS movement
ON Candle.completed
HORIZONS 1m, 2m
GROUP BY Candle.direction
AT HORIZON 2m
ORDER BY movement DESC;
```

The grouping still uses only information available at the anchor.
The ranking is a descriptive output based on observed future outcomes,
not a causal signal or independent validation.
