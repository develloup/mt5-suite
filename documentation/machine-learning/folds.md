# Specialized ML fold workflows

Pipeline-Py includes commands for consuming a specific frozen,
ML-ready research dataset collection. They are not general
replacements for the standalone split/train tools.
They require the user's own compatible upstream material; the
suite does not distribute the production datasets or definitions.

## Input contract

`mt5-run-ml-folds` accepts YAML with `kind: ml_ready_walk_forward`,
a dataset section identifying the collection directory, case,
fold count, feature count and provenance hashes, a training
section identifying horizons and LightGBM parameters, and an
output_dir. Paths are resolved relative to `--project-root`.

The collection directory must contain `metadata.json` with
kind `ml_ready_dataset_collection`. Its parent contains the
matching original collection metadata of kind `ml_dataset_collection`.
Each `fold-NNN` subdirectory contains metadata of kind
`ml_ready_fold_metadata`, processed feature column names,
preprocessor hash, feature matrices `X_train.parquet`,
`X_validation.parquet`, `X_test.parquet`, and matching per-split
label files identified by metadata. Index metadata is required
for the later signal-export path.

The runner checks case, fold counts, feature counts, requested
horizons, provenance and exact ordered feature columns. The implementation
records its specialized M5 market contract in the model definitions: it is
not a generic arbitrary-timeframe dataset interface.
Targets use `forward_return_atr_<horizon>` (or an unambiguous
single-column label matrix); inputs must be finite.
This runner is specialized for regression on already processed
research features and records the corresponding canonical artifacts.
Do not point it at the generic `splits` directory of the tutorial.

## Configuration key reference

| Section | Key | Purpose |
| --- | --- | --- |
| dataset | ml_ready_dir | Collection path relative to project root. |
| dataset | case, fold_count, feature_count | Must equal collection metadata. |
| dataset | recommendations_sha256, fold_plan_sha256 | Must equal original research provenance. |
| training | horizons | Nonempty list present in ML-ready metadata. |
| training | params | LightGBM regression trainer parameters. |
| training | seed, early_stopping_patience | Optional, defaults 42 and 50. |
| root | output_dir | Artifact output relative to project root. |
| analysis | top_coverages, cost_atr_scenarios | Optional analysis sensitivity scenarios. |
| execution_probe | symbol, horizon, top_coverage | Single-symbol signal-export selection. Coverage is a fraction with an integral percentage (for example 0.25). |
| execution_probe.market_hours_audit | suspect_utc_hours, regular_utc_hours, regular_weekdays | UTC hour and weekday filters (Monday = 0). |
| execution_probe.market_hours_audit | cost_atr | Nonnegative cost proxy, default 0.1. |

Read actual provenance values from the original metadata instead
of inventing them. A collection satisfying the metadata check
must still contain the required consistent fold matrices.
## Run and inspect folds

Invocation forms when your own compatible `experiment.yaml`
and project dataset already exist:

```bash
mt5-run-ml-folds --config experiment.yaml --project-root ./Experiment \
  --fold-start 0 --fold-end 0 --dry-run
mt5-run-ml-folds --config experiment.yaml --project-root ./Experiment \
  --fold-start 0 --fold-end 0
mt5-analyze-ml-folds --config experiment.yaml --project-root ./Experiment \
  --fold-start 0 --fold-end 0
```

Fold bounds are inclusive, default start zero, end the final fold.
The runner accepts `--output` and `--dry-run`; dry-run checks
collection identity and lists expected runs without model fitting.
Training saves per-horizon/per-fold canonical model artifacts,
test predictions and `evaluation.json` summaries. Analysis reads
existing runs and produces `per_fold.csv`, `aggregates.csv` and
`report.json`. Coverage and cost scenarios in the analysis
configuration are sensitivity inputs, not realized broker costs.
If overriding the output path during training, ensure the later
analysis points to that artifact root in its config.

## Signal export

```bash
mt5-export-ml-signals --config experiment.yaml --project-root ./Experiment
mt5-audit-ml-signal-hours --config experiment.yaml --project-root ./Experiment
```

Export requires the config's execution probe settings, a single
symbol from the research collection, an available horizon
(15m, 30m or 1h), and complete matching fold predictions.
It selects signals using a threshold derived from validation
predictions, verifies test prediction/target alignment and
excludes overlapping exported events. It emits:

| File | Purpose |
| --- | --- |
| `signals.csv` | Execution-oriented signal feed, without future result labels. |
| `research_audit_do_not_load_in_ea.csv` | Diagnostic file with actual forward outcomes; never an EA input. |
| `manifest.json` | Export identity, provenance, sample counts and assumptions. |

The feed records signal and candle-opening UTC times, expiry,
symbol, side, predicted ATR-scaled return, threshold, ATR, fold
and horizon. This is a frozen signal export, not live inference
against incoming ticks.

The market-hours audit checks feed/diagnostic alignment and
provenance and analyzes configured UTC hours and weekdays.
It emits `report.json` plus filtered feed CSVs that preserve
only execution-feed columns. It uses an ATR-scaled cost proxy,
not actual simulated trading. An audit can block EA usage or
require further MarketStore parity and fresh validation; neither
status is a profitability certification.

Inspect the input data and definitions independently. The
[research label-integrity tool](../research/analysis.md) can
check compatible existing datasets and signal exports against
a separate data source. Development fold results are not untouched
out-of-sample results, even if a report refers to test folds.
