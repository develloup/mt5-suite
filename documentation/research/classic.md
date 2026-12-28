# Classic JSON research

<!-- release-review-required -->

> **Draft:** Review against the latest published stable release before publication.

The classic engine reads `ResearchQuery` definitions (version 1)
and creates a structured market profile. It is separate from the
MRQL JSON-v2 aggregate engine. It supports discovery and specific
typed hypotheses, not arbitrary MRQL expressions inside JSON.

## Discovery query

Save as `classic.json` in the tutorial workspace:

```json
{
  "version": 1,
  "mode": "discovery",
  "market": {"symbol": "TESTFX"},
  "data": {"timeframe": "M1"},
  "period": {
    "start": "2025-07-02T00:00:00Z",
    "end": "2025-07-02T00:23:00Z"
  },
  "horizons": ["1m", "2m"],
  "dimensions": ["recurring_sequences"],
  "sequence_lengths": [2, 3],
  "min_pattern_occurrences": 2
}
```

```bash
mt5-research run --query classic.json --store-dir ./ResearchStore \
  --source synthetic --output ./classic-result
```

This tests the research machinery only. The classic period uses
candle opening bounds, including the end opening. The minimal
synthetic sample is intentionally not representative of a market.

| Field | Purpose |
| --- | --- |
| `mode` | `discovery` (default) or `hypothesis`. |
| `market.symbol` | Nonempty market symbol. |
| `data.timeframe` | Candle timeframe; can be overridden on the CLI. |
| `period.start`, `period.end` | ISO timestamps with start before end. |
| `horizons` | Positive durations using s, m, h, d; defaults include 5m through 1d. |
| `dimensions` | Discovery dimensions; recurring sequences when empty or explicitly requested. |
| `sequence_lengths` | Integers in the range 2–12, default 2, 3, 4. |
| `min_pattern_occurrences` | Minimum recurring pattern observations (default 50). |
| `hypothesis` | Required object for hypothesis mode. |

## Hypothesis mode

The classic engine dispatches the hypothesis using its exact
`hypothesis.kind` value.

| Kind | Configuration areas | Analysis |
| --- | --- | --- |
| `impulse_retrace` | `impulse_bars`, `retrace_bars`, `outcome_bars`, `min_impulse_bp`, `min_retracement` | Close-based initial movement, retracement and subsequent direction. |
| `anchored_impulse_retrace` | `anchor`, `initial_move`, `retrace`, `outcomes`, `segmentation`, validation and execution settings | Anchored events, directional outcomes, segmentation and validation. |
| `trend_continuation` | `signal`, `sample_mode`, `outcomes` | Configured trend signal, directional continuation and ATR-scaled outcomes. |
| `level_breakout` | `level`, `breakout`, `outcomes` | Level crossings, subsequent movement, sustained/fakeout diagnostics. |

For a mechanical check of the first engine, save as `hypothesis.json`.
These short windows and thresholds are chosen solely for the
independently generated TESTFX prices. They do not represent a
market research hypothesis intended for production use.

```json
{
  "version": 1,
  "mode": "hypothesis",
  "market": {"symbol": "TESTFX"},
  "data": {"timeframe": "M1"},
  "period": {
    "start": "2025-07-02T00:00:00Z",
    "end": "2025-07-02T00:23:00Z"
  },
  "horizons": ["2m"],
  "hypothesis": {
    "kind": "impulse_retrace",
    "impulse_bars": 2,
    "retrace_bars": 1,
    "outcome_bars": 2,
    "min_impulse_bp": 0.1,
    "min_retracement": 0.1
  }
}
```

```bash
mt5-research run --query hypothesis.json --store-dir ./ResearchStore \
  --source synthetic --output ./hypothesis-demo
```

The simple engine uses offsets in the sequence of candle closes.
Retracement is the absolute change from impulse end divided by
the absolute initial movement. Reversal probability excludes neutral
post-pattern moves from its denominator. It is not a gap-aware
MRQL horizon evaluation or an execution backtest.

More specialized hypotheses use kind-specific parameters rather
than an arbitrary algorithm name. A concrete production strategy
or proprietary hypothesis configuration is not provided here.

## Other input modes

Use repeatable `--candle-file FILE` for compatible existing candle files
instead of the store. Optional repeatable `--tick-file FILE` supplies
tick inputs. A file collection must correspond to the query's market
and timeframe; no implicit symbol reconciliation is performed.
For store access supply the source and optionally a revision.
The `--timeframe` option overrides the query timeframe.

`--sec-root` accepts a local SEC data cache root. To inspect cached SEC
availability independently use `sec-status --sec-root DIR --identifier ID`.
This is cache inspection, not an EDGAR download or automatic event
enrichment of MRQL.

## Output directory

| Artifact | Content |
| --- | --- |
| `manifest.json` | Run ID, market, mode, query version and artifact list. |
| `market-profile.json` | Complete profile including coverage and research evidence. |
| `observations.json` | Structured observations. |
| `findings.json` | Findings passing the engine's thresholds. |
| `corridors.json` | Research directions inferred from current evidence. |
| `report.txt` | Human-readable findings, corridors and open questions. |

Some hypothesis modes also produce specialized analysis artifacts.
No findings or corridors is a possible valid outcome. Neither
a corridor nor an observed pattern is a validated trading strategy.
Use [studies](studies.md) to repeat cases and [post-analysis](analysis.md)
to examine existing compatible hypothesis results.
