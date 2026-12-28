# MRQL results, explanations and comparison

<!-- release-review-required -->

> **Draft:** Review against the latest published stable release before publication.

`query run` returns one JSON result for a SELECT. Discovery and
comparison return their own JSON contracts. Keep definitions and
results separate.

## Interpret an execution result

| Field | Meaning |
| --- | --- |
| `version`, `execution` | Result schema version and execution identifier. |
| `symbol`, `timeframe`, `anchor` | Market identity and event anchor. |
| `events` | Number of selected anchor events. |
| `metrics` | Event-level SELECT aggregates by alias. |
| `horizons` | Forward result rows with duration, samples, selected forward metrics and built-in summary statistics. |
| `groups` | Optional grouped rows with numbered group keys, events, metrics and horizons. |
| `diagnostics` | Input candle count, candle count in event period, pattern/WHERE matches and first/last opening times. |
| `notes` | Runtime assumptions. |
| `query_sha256` | Identity of the normalized, validated query. |
| `data` | Resolved store path, source and revision information. |

The standard horizon summaries include mean and median return,
positive-return probability and median favorable/adverse excursion.
Metrics using Future are in per-horizon `metrics` rather than in
top-level event metrics.

Use aliases for stable names when consuming JSON downstream.
Without aliases the runtime generates names. A null result
means an unavailable statistic rather than zero. Review diagnostic
counts before comparing two apparently different means.

## Explain before running

```bash
mt5-research query explain --file forward.mrql --output forward-plan.json
mt5-research query capabilities --output capabilities.json
```

Explanation describes the validated query and logical execution;
it is not a database performance estimate and does not read the store.
The capability report describes runtime adapters; it does not confirm
data availability. A failure during run can still occur after validation.

## Compare saved outcomes

Run the forward example twice:

```bash
mt5-research query run --file forward.mrql --store-dir ./ResearchStore \
  --output left.json
mt5-research query run --file forward.mrql --store-dir ./ResearchStore \
  --output right.json
mt5-research query compare --left left.json --right right.json \
  --output comparison.json
```

The comparison does not reload market data. Both results must describe
the same symbol and timeframe. It compares common finite numeric metrics
and common horizons. Deltas are right minus left. Identical runs
on unchanged inputs should have zero numeric differences.

For one selected horizon, save as `compare.mrql`:

```mrql
COMPARE 'left.json' WITH 'right.json' AT HORIZON 2m;
```

```bash
mt5-research query compare --file compare.mrql
```

Paths in the statement resolve relative to that statement's directory.
Both saved results must contain the selected horizon.
A successfully calculated delta is not a statistically significant
difference. Verify that query changes, source, timeframe, revision,
cost assumptions and sample populations justify the comparison.

## Retain reproducibility information

`query_sha256` identifies the canonical query, not the data or
all CLI overrides. Inspect `data` for requested and
resolved revisions, revision status, source and store path.
Discovery additionally records the canonical discovery plan identity.
Retain the actual definition, plan, release version and output as
separate experimental records.

These output files can contain private research findings and local
paths. Review before sharing; do not include private experimental
results in suite release assets.
