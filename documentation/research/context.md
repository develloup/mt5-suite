# Query context and market data

<!-- release-review-required -->

> **Draft:** Review against the latest published stable release before publication.

MRQL uses one symbol, timeframe and observation period per query.
MarketStore data selection is independent of the query's event filters.

```mrql
CONTEXT SYMBOL TESTFX TIMEFRAME M1
    FROM '2025-07-02T00:00:00Z' TO '2025-07-02T00:24:00Z'
    SOURCE synthetic CALENDAR utc;
SELECT count() AS samples
ON Candle.completed;
```

| Context field | Purpose |
| --- | --- |
| `SYMBOL` | Store instrument identifier. |
| `TIMEFRAME` | Candle timeframe; corresponding series must exist in the store. |
| `FROM` / `TO` | ISO date/time; start must precede end. Prefer explicit UTC timestamps. |
| `SOURCE` | Store provider identity; can be supplied or overridden on the CLI. |
| `REVISION` | Optional integer store revision. |
| `CALENDAR` | Candle calendar mode; default `utc`. |
| `TIMEZONE` | Timezone used with timezone calendar mode. |
| `FIXED_OFFSET_SECONDS` | Fixed offset in seconds, divisible by 60 for the Common provider. |
| `BOUNDARY_DIR` | Boundary-file directory for MT5 boundary calendar mode. |

The runtime accepts fixed-duration timeframe identifiers such as M1, M5, H1
and D1 (M, H or D followed by a positive integer). Weekly and
calendar-month intervals are not supported by this candle-close executor.

The supported calendar modes are `utc`, `timezone`, `fixed-offset`
and `mt5-boundaries`. The Common provider resolves candles through the selected calendar.
Check that the requested series and calendar are available; a calendar
change may alter candle boundaries and counts. See [market-data calendars](../market-data/calendar.md)
for store-level semantics. Quote paths and timezones in MRQL where needed.

## Reproducible inputs

```bash
mt5-research query run --file ranges.mrql --store-dir ./ResearchStore \
  --source synthetic --output ranges-result.json
```

To pin a revision, add `--revision N` using an actual revision reported
by your store, or set `REVISION N` inside the context. A CLI override
takes precedence over the definition. Record both requested and resolved
revisions in results; if the backend cannot resolve a revision, avoid
claiming that this run is pinned.

An ordinary latest-revision query can produce different results after
an importer updates the same store. Save the definition, output,
suite release and data revision together.

## Time boundaries

MRQL selects by event availability, not bar-opening timestamp.
For a one-minute candle opened at 00:00 UTC, the completed event
is available at 00:01. The event-selection interval is
`FROM <= available_at < TO`.

The provider retrieves candles by opening time (including the end
opening bound). Forward-window availability is evaluated from the
retrieved frame: windows must contain all required consecutive
candles. A complete forward window can finish after the last
eligible anchor, so inspect its sample count and the supplied data
bounds rather than assuming it shares an event filter.

Classic JSON research uses a candle-opening interval instead.
Do not compare counts blindly across the two engines.

Event clock predicates such as `during('00:00', '01:00')` are
based on UTC event availability, regardless of the host time zone
or a session binding. Daylight-saving classification through Session
is a separate civil-time calculation.
