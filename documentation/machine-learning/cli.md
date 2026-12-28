# Machine Learning CLI

All commands in this chapter belong to the Python toolchain.
Activate the configured v1.1.0 environment and use `--help`
to inspect arguments before processing your own data.

## Common-Py commands

| Command | Required arguments | Optional arguments |
| --- | --- | --- |
| `mt5-generate-features` | --input, --config, --output | None |
| `mt5-generate-labels` | --input, --config, --output | None |
| `mt5-generate-training-dataset` | --candles, --features, --labels, --output | --config |
| `mt5-split-training-dataset` | --input, --config, --output-dir | --format |
| `mt5-preprocess-training-dataset` | --train, --validation, --test, --config, --output-dir | --format, --feature-columns |
| `mt5-train-model` | --train, --validation, --config, --output-dir | --preprocessing-state |
| `mt5-predict-model` | --model, --input, --output | None |
| `mt5-build-sequences` | --train, --validation, --test, --config, --feature-columns, --target-column, --output-dir | --expected-time-delta |
| `mt5-train-sequence-model` | --train, --validation, --config, --output-dir | None |
| `mt5-predict-sequence-model` | --model, --input, --output | None |
| `mt5-convert-pytorch-checkpoint` | --input, --output | None |
| `mt5-create-benchmark-run` | --model, --run-id, --output | IDs, periods, config references, tags |
| `mt5-compare-benchmarks` | --run (repeatable), --config, --output | None |

Feature, label and dataset commands operate on files. Split,
preprocessing, training and sequence building write directories.
Predictors expect model artifact directories, not individual
weight files. See the [artifact compatibility note](export.md).

## Models-Py and Pipeline-Py commands

| Command | Required arguments | Optional arguments |
| --- | --- | --- |
| `mt5-model-check` | Definition path (positional) | --schema-only |
| `mt5-run-ml-folds` | --config, --project-root | --output, --fold-start, --fold-end, --dry-run |
| `mt5-analyze-ml-folds` | --config, --project-root | --output, --fold-start, --fold-end |
| `mt5-export-ml-signals` | --config, --project-root | --output |
| `mt5-audit-ml-signal-hours` | --config, --project-root | --input, --output |
| `mt5-compare-evaluations` | One or more evaluation files/directories (positional) | --format, --sort, --ascending |

The specialized fold tools need [matching research collections](folds.md).
`mt5-run-pipeline` and `mt5-compile-pisl` are documented under
[Pipelines](../pipelines/index.md). Research commands, including
the existing label integrity audit, are documented under
[Research](../research/index.md).

## Troubleshooting

| Symptom | Check |
| --- | --- |
| Unknown factory | Exact registered identifier and backend installation. |
| Missing OHLC/source column | Candle input schema and chosen feature/label source. |
| Too few complete dataset rows | Warm-up, future target horizon, gap handling and drops. |
| Empty split / overlapping ranges | UTC timestamps, inclusive versus half-open boundaries and purge settings. |
| Missing/invalid model metadata | Canonical versus standalone artifact layout. |
| Missing class or probability mismatch | Task type, observed class mapping and feature/label definitions. |
| ImportError for ML backend | Required dependency and selected Python profile. |
| Sequence window error | Window length, offset, split size and exact time delta. |

Check exit codes; old output files can survive failed commands.
For general environment problems see
[installation troubleshooting](../troubleshooting/installation.md).
