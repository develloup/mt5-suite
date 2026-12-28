# Study matrices

<!-- release-review-required -->

> **Draft:** Review against the latest published stable release before publication.

A study runs variations of a classic ResearchQuery across named
cases and symbols. Use it for repeatable comparisons using the
classic market-profile output; use MRQL DISCOVER for bounded
MRQL binding-parameter grids.

## Define a study

Start with `classic.json` from [classic research](classic.md).
Save the following as `study.json` in the same directory:

```json
{
  "version": 1,
  "kind": "study_matrix",
  "name": "synthetic-sequence-study",
  "template": "classic.json",
  "symbols": ["TESTFX"],
  "cases": [
    {"name": "two-candles", "overrides": {"sequence_lengths": [2]}},
    {"name": "three-candles", "overrides": {"sequence_lengths": [3]}}
  ]
}
```

```bash
mt5-research study --study study.json --store-dir ./ResearchStore \
  --source synthetic --output ./study-result --jobs 1
mt5-research summarize-study --input ./study-result
```

The template path is relative to the study file. Each case must
have a name and a nonempty symbol selection (its own symbols or
the study-wide list). A symbol can be a string or an object
with symbol, role, asset_class and overrides. Output directory
names are derived from normalized case and symbol names; duplicates
are rejected.

## Resolution rules

The engine makes an independent copy of the template and merges
overrides in this order:

1. Study-wide overrides.
2. Case-specific overrides.
3. Symbol-specific overrides.
4. Resolved symbol, optional case anchor and CLI timeframe override.

Nested objects are merged; other values such as arrays are
replaced (not concatenated). A case-specific anchor is placed in
the resolved hypothesis definition. Each resolved query is typed
and validated before execution.

`--jobs` controls parallel case evaluation; start with one worker
when diagnosing a study. `--continue-on-error` permits other
runs to proceed after a case error. Inspect the manifest for
failed cases and their error files; a partial study is not the
same as a complete one. Use a new output directory for each study.

## Read the study output

Each case/symbol has its own run directory with the usual classic
artifacts. Study-level files include `study-manifest.json`,
`study-summary.json`, `study-ranking.json` and `study-report.txt`.
Specialized aggregators may provide additional summaries for
compatible hypothesis types. `summarize-study` aggregates an
existing study; it does not rerun raw market data.

Compare runs with compatible definitions and data coverage.
Changing both symbol and experiment parameters at once makes
attribution difficult. Retain the template, matrix and resolved
case definitions with the study record. Rankings are evidence
for follow-up, not a recommendation to trade.
