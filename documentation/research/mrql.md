# MRQL language

<!-- release-review-required -->

> **Draft:** Review against the latest published stable release before publication.

MRQL describes statistics about historical market events. In v1.1.0
the supported execution path is candle based. It does not expose a
general SQL database, mutable variables or an order-execution engine.

## Structure of a SELECT query

| Clause | Meaning |
| --- | --- |
| `CONTEXT ...;` | Required market and time context. |
| `LET name = Object(parameter = value);` | Optional named object with typed parameters; repeat for additional bindings. |
| `SELECT ...` | One or more supported aggregate expressions with optional `AS` aliases. |
| `WHERE ...` | Optional predicate evaluated at the anchor event. |
| `ON Object.event` | Required for runtime execution; can reference a binding. |
| `HORIZONS ...` | Optional list of forward durations, required for future expressions. |
| `GROUP BY ...` | Optional event-property grouping. |
| `AT HORIZON ...` | Select a horizon for grouped result filtering or ordering. |
| `HAVING ...` | Filter aggregate groups. |
| `ORDER BY alias ASC/DESC` | Order grouped rows by result aliases. |
| `LIMIT n` | Limit the returned groups. |

Use the clauses in the order shown. Context and each binding end in a
semicolon, followed by a SELECT statement ending in a semicolon.
Keywords are case insensitive; preserve the spelling of object and
property names. Use quoted strings, integer or decimal literals,
duration tokens such as `2m`, and direction constants `UP`,
`DOWN` and `NEUTRAL`. Line comments begin with `--`.

## Bind a rolling object

```mrql
CONTEXT SYMBOL TESTFX TIMEFRAME M1
    FROM '2025-07-02T00:00:00Z' TO '2025-07-02T00:24:00Z'
    SOURCE synthetic;
LET series = CandleSeries(period = 3);
SELECT count() AS samples, mean(series.mean) AS rolling_mean
WHERE series.mean IS NOT NULL
ON Candle.completed;
```

Save the query as `rolling.mrql` and run it using the
[synthetic store](workflow.md):

```bash
mt5-research query validate --file rolling.mrql --output rolling.json
mt5-research query explain --file rolling.mrql
mt5-research query run --file rolling.json --store-dir ./ResearchStore
```

The binding describes a rolling statistic; its properties need not
have an event of their own. Its values are evaluated at the candle
completion anchor. The WHERE clause excludes unavailable rolling means.

## JSON-v2

`query validate --output FILE` serializes the parsed, semantically
validated query into a normalized JSON definition. This is the
supported way to obtain a machine-readable query without manually
constructing its AST. The same definition may be reloaded with
`query run`. The language version in the JSON is not the MarketStore
format or suite release number.

Use `query capabilities` to distinguish executable properties and
events from catalog declarations; `validate` alone does not guarantee
runtime execution of every catalog object.

See [objects](objects.md), [expressions](expressions.md),
[event semantics](events.md) and [bounded discovery](discovery.md).
