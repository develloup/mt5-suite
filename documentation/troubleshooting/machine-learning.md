# Diagnosing machine learning

## Identify the first failed stage

| Stage | Check before continuing |
| --- | --- |
| Feature/label generation | Candle order, time context, factory support, lookback/forward horizon |
| Dataset assembly | Time alignment, selected columns and row counts at each join |
| Split | Nonoverlapping temporal partitions and expected counts |
| Preprocessing | State fitted only on training split and reused for evaluation |
| Training | Compatible task, target, classes, input dimensions, backend and configuration |
| Prediction | Actual artifact contract, feature order, fitted transform and input shape |
| Evaluation | Label alignment, evaluation partition, metrics and intended output |
| Native export | Canonical schema, compatible backend serialization and native feature support |

Use [machine-learning commands](../reference/cli-ml.md) for individual stages and [workflow](../machine-learning/workflow.md) for a reproducible example.

## Data preparation problems

| Symptom | Inspect |
| --- | --- |
| Unknown feature/label | Released factory and parameters |
| Many missing feature values | Required history, gaps, nonfinite source data and window length |
| Labels absent near interval end | Required future horizon and eligible observations |
| Dataset becomes empty after join | Timestamp representation, calendar, symbol/timeframe and overlapping coverage |
| Duplicate rows | Input identity, alignment and join assumptions |
| Training/validation/test set empty | Date boundaries, split configuration, filtering and sequence-window context |
| Feature columns different in validation | Same declared definitions, order and fitted state |

Inspect counts and a few representative timestamps before and after each stage. Keep the original raw data and generate small intermediate outputs separately. Do not fill missing future labels with zero or shift inputs simply to produce more rows.

Check [features and labels](../machine-learning/features-labels.md), [datasets](../machine-learning/datasets.md) and [feature reference](../machine-learning/feature-reference.md).

## Training fails

Check the first exception, installed model backend, actual resolved configuration and target schema. Confirm training data is not empty, includes the expected feature count and compatible target shape. For classification inspect actual class counts per relevant partition; for regression inspect finite target values. For sequences verify window length and input dimensions according to [sequence models](../machine-learning/sequences.md).

Reduce the case to a small valid train/validation input. Keep the same backend and task while diagnosing. A dependency error cannot be fixed by changing the model's labels; a target error cannot be fixed by switching Python profiles.

## Prediction cannot consume the trained model

For a canonical artifact directory:

```bash
mt5-model-check --schema-only ./canonical-model
mt5-model-check ./canonical-model
```

This is not a native prediction test. Compare the expected framework, artifact schema, model filename, ordered features, state and actual input against the [artifact export contract](../machine-learning/export.md). The standalone trainer's output does not automatically have the canonical packaging expected by a different tool.

When predicting on a test dataset, confirm the input file contains the same ordered feature definitions and corresponding preprocessing, without leaked targets. Use the tabular or sequence prediction command that matches the actual artifact.

## Metrics appear unexpectedly good or bad

First verify the evaluation rather than selecting a model based on the number alone:

- Confirm evaluation uses the intended held-out interval and that fitting/preprocessing did not consume future or evaluation data.
- Compare label horizons, eligible rows, target semantics, task type and class distribution.
- Verify timestamps and prediction-to-label alignment. A missing prediction must not be interpreted as a zero value without a documented rule.
- Inspect metric definitions and row counts. Accuracy and balanced accuracy measure different aspects of classification; regression metrics use their own scales.
- Repeat on the same persisted artifact and fixed evaluation input before changing training parameters.

High validation performance does not establish future trading outcomes. An evaluation report measures its declared samples and assumptions.

## Fold workflows and signals

Specialized ML fold commands expect the corresponding ML-ready collection and provenance, including fold counts and hashes. Do not point them at an arbitrary CSV directory. Use the single-fold dry-run documented in [ML folds](../machine-learning/folds.md) with your own valid configuration.

If signal export fails, check model/fold results, configured symbol, horizon, coverage selection and required evaluation output. Review the export manifest. The `research_audit_do_not_load_in_ea.csv` file contains actual future outcomes and must never be used as an EA signal input. Use the intended `signals.csv` feed, not the audit data.

## Python versus native inference

First establish correct Python prediction and artifact compatibility, then follow [inference troubleshooting](inference.md) for the native backend and completed-candle inputs. Do not remove real preprocessing state to pass a native schema check. A compatible artifact can still produce different results if input order, calculation parameters or time alignment differ.
