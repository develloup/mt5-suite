# Evaluation and predictions

Evaluation must preserve the distinction between training,
validation and independent test. Validation chooses training
parameters; a test interval consulted repeatedly for tuning
becomes development data. Trading performance needs separate
simulation with realistic market data and execution semantics.

## Validation metrics

| Task | Default metrics |
| --- | --- |
| Binary classification | accuracy, balanced_accuracy, f1, log_loss |
| Multiclass classification | accuracy, balanced_accuracy, f1_macro, log_loss |
| Regression | mae, rmse, r2 |

Balanced accuracy averages per-class recall, which helps when class
frequencies differ. Log loss evaluates predicted probabilities;
F1 and F1 macro summarize precision and recall. MAE and RMSE
express regression error in target units, whereas R2 measures
explained variation. A target normalized by ATR produces a
different error interpretation than a price or fractional return.

These metrics do not measure slippage, spread, realized drawdown,
capital exposure or trade profitability.

## Predict with a compatible artifact

The following invocation forms require a canonical artifact
generated separately by a matching pipeline. Substitute the
explicit artifact path and prepare raw, ordered features with the
same definitions as training.

```bash
mt5-predict-model --model ./canonical-model \
  --input splits/test.csv --output predictions.csv
```

The tabular predictor selects the features in artifact order and
applies saved preprocessing state if present. In the example
`splits/test.csv` is intentionally raw, not the already scaled
`prepared/test.csv`. The target column, if present, is not
selected as an inference feature unless incorrectly declared in
the model. Input supports CSV, Parquet or compatible feature and
training dataset binary files. Output supports CSV or Parquet.

A compatible canonical sequence artifact is used separately:

```bash
mt5-predict-sequence-model --model ./canonical-sequence-model \
  --input sequences/test.npz --output sequence-predictions.csv
```

This tool reads a sequence NPZ (the sequence format contains y
as well as X). It does not generate deployment windows from live
market data. The array must follow the trained feature order and
preprocessing convention. The sequence predictor uses X as supplied;
it does not fit or apply the tabular preprocessing pipeline.

## Output contract

The prediction result contains N predictions (one-dimensional),
optional probabilities with shape (N,) or (N,C), and optional
time with N entries. The file contains `prediction`, optionally
`time`, `probability` or `probability_0` through
`probability_<C-1>`. Probability column indices should be interpreted
using the artifact's class mapping instead of guessing class IDs.

Prediction does not calculate an independent test metric by itself.
Join against known test labels by checked timestamps/row identity
in a separate evaluation; never supply those labels to the model
as features. For sequence output, the time marks the last input
candle's timestamp, not the timestamp of an observed future target.

## Compare durable pipeline evaluations

```bash
mt5-compare-evaluations ./run-a ./run-b --format json
mt5-compare-evaluations ./run-a ./run-b \
  --format table --sort classification.balanced_accuracy
```

The command accepts canonical `evaluation.json` files or
directories searched recursively for evaluation files.
`--ascending` sorts in ascending order when a metric is selected.
Use equivalent tasks, comparable splits and result contracts.
A standalone metrics.json or a legacy fold summary is not
automatically a canonical EvaluationResult.

See [ML folds](folds.md) for specialized frozen research data
workflows and [benchmarks](benchmarks.md) for explicit benchmark
run comparisons. Compare strategy behavior through the
[simulator](../simulator/index.md) rather than interpreting a raw
predictive error as a trading result.
