# Bounded MRQL discovery

<!-- release-review-required -->

> **Draft:** Review against the latest published stable release before publication.

Discovery evaluates an explicitly bounded parameter grid, not an
unrestricted search for profitable strategies. It uses the same
query language, data provider and forward-window semantics.

## Native discovery plan

Save as `discover.mrql` using the tutorial store:

```mrql
CONTEXT SYMBOL TESTFX TIMEFRAME M1
    FROM '2025-07-02T00:00:00Z' TO '2025-07-02T00:24:00Z'
    SOURCE synthetic;
LET seq = CandleSequence(length = 2);
SELECT count() AS n, mean(Future.return_bp) AS movement
ON seq.completed
HORIZONS 2m;
DISCOVER
    VARY seq.length IN (1, 2, 3)
    HORIZON 2m
    METRIC mean_return_bp
    VALIDATE CALENDAR_YEAR
    MIN_SAMPLES 1
    MIN_YEARS 1
    MAX_CANDIDATES 3
    LIMIT 3;
```

```bash
mt5-research query discover --file discover.mrql \
  --store-dir ./ResearchStore --output discovery-result.json
```

DISCOVER is a standalone line-oriented clause appended to a
complete SELECT. Each setting occupies its own line. The selected
horizon must occur in the SELECT's HORIZONS list. The one-year,
one-sample thresholds are only for verifying the example's mechanics.

## JSON plan

Alternatively, save the SELECT part of the preceding example as
`sequence.mrql` and save the following as `plan.json`:

```json
{
  "query_file": "sequence.mrql",
  "vary": [
    {"binding": "seq", "parameter": "length", "values": [1, 2, 3]}
  ],
  "horizon": "2m",
  "metric": "mean_return_bp",
  "validation": "calendar_year",
  "min_samples": 1,
  "min_years": 1,
  "max_candidates": 3,
  "limit": 3
}
```

```bash
mt5-research query discover --file plan.json --store-dir ./ResearchStore
```

Only existing explicitly bound parameters can be varied. Each
variation contains 1–16 distinct literals of the required type.
Candidate count is the product of the variation lengths.
The default maximum is 64; the configurable bound is 1–256.
A candidate with an invalid parameter combination fails validation.

## Validation modes and metrics

| Parameter | Meaning |
| --- | --- |
| `METRIC` | `positive_return_probability`, `mean_return_bp` or `median_return_bp`; independent of the SELECT aliases. |
| `HORIZON` | The single forward horizon used to evaluate candidates. |
| `MIN_SAMPLES` | Minimum qualifying samples (default 30). |
| `MIN_YEARS` | Minimum qualifying calendar years for calendar-year evaluation (default 2). |
| `MAX_CANDIDATES` | Bound on Cartesian grid size. |
| `LIMIT` | Limit on returned ranking for calendar-year discovery (default 20). |
| `VALIDATE CALENDAR_YEAR` | Evaluate within each year's data boundaries, rank eligible candidates. |
| `VALIDATE WALK_FORWARD` | Select on training years and evaluate on separate subsequent test years. |
| `TRAIN_YEARS`, `TEST_YEARS`, `STEP_YEARS` | Positive year counts; applicable to walk-forward mode only. |

Calendar-year analysis is descriptive: candidates are ranked on
the same data being described. Even consistent calendar-year
metrics are not independent out-of-sample results. The ranking score
is the unweighted median of qualifying yearly metrics; input candles
are restricted to each year to prevent horizons crossing its boundary.

For walk-forward evaluation, use a context with sufficient data
over multiple complete UTC calendar years (partial years are excluded) and replace the validation settings with
`VALIDATE WALK_FORWARD`, for example `TRAIN_YEARS 2`,
`TEST_YEARS 1` and `STEP_YEARS 1` (each on its own line).
The implementation chooses a training candidate per fold and
then evaluates that candidate on the later test interval. Never
tune the grid by repeatedly selecting on the reported test results.

Review qualifying candidates, per-year scores or fold status and
sample counts. A fold with no eligible training candidate is a
valid outcome. Retain the base query, plan hash, data revision and
output. The synthetic example is not sufficient for walk-forward
evaluation or any trading conclusion.
