# Datasets and preprocessing

The dataset tools combine timestamped candles, computed features
and training labels, then produce time-separated splits and reusable
preprocessing state. They operate on files rather than directly
on market-data storage directories.

## Join datasets

```bash
mt5-generate-training-dataset --candles candles.csv --features features.csv \
  --labels labels.csv --config dataset.yaml --output dataset.csv
```

The dataset builder normalizes times to UTC, rejects duplicate
timestamps in each input, sorts by time, and left-joins features
and labels onto the candle time axis one-to-one. Feature or label
rows cannot introduce new candle timestamps. Missing matches
stay missing; non-time column names may not overlap.

The optional YAML accepts the following settings (directly or
inside `params`):

| Setting | Meaning |
| --- | --- |
| `columns.candles` | Select candle columns. Use [] to retain only the time base. |
| `columns.features` | Select emitted feature columns. |
| `columns.labels` | Select labels. |
| `dropna` | none (default), features, labels, features_and_labels, all. |
| `sampling.mode` | all (default) or transition. |
| `sampling.predicates` | Comparisons using column, op, value; gt/ge/lt/le/eq/ne. |
| `sampling.state_column` | Required state column for transition mode. |

An omitted column selection or `"*"` retains all non-time columns
from that input. Column order is candles, features, labels after
the time column. The sampling operation is not random
undersampling: transition mode selects according to changes of a
configured state column. Choose state and predicates using only
information available at prediction time. Dropping rows changes
the relationship between row offsets and market time.

Example configuration selecting all features but only one label:

```yaml
columns:
  candles: []
  features: "*"
  labels: [next_change]
dropna: features_and_labels
```

## Chronological and walk-forward splits

The [tutorial](workflow.md) defines nonoverlapping inclusive
ranges for train, validation and test using `split.chronological`.
Times are normalized to UTC. The splitter rejects overlapping
ranges and empty outputs. Use chronologically ordered ranges,
not merely nonoverlapping ranges.

`split.walk_forward` instead creates repeated time-based folds.
Save as `walk.yaml` for the 180-minute sample:

```yaml
factory: split.walk_forward
params:
  train_window: "40min"
  validation_window: "20min"
  test_window: "20min"
  step: "20min"
  expanding: false
  purge_bars: 2
```

```bash
mt5-split-training-dataset --input dataset.csv --config walk.yaml \
  --output-dir walk-splits --format csv
```

Walk-forward windows use fixed pandas Timedelta durations and
half-open bounds. `expanding: true` (default) keeps the training
start anchored to the beginning of the dataset; false rolls the
window forward. Test window is optional in this mode.
Results are `fold_000/train.csv`, `validation.csv` and,
if configured, `test.csv`, followed by later folds.

`purge_bars` defaults to zero. It removes trailing retained rows
from train and validation to reduce boundary leakage. It is not
a comprehensive label-dependency analysis. For actual experiments,
derive purging/embargo requirements from the timestamp at which
each label becomes available, including horizon and sequence offset.

## Preprocessing

Supported processors:

| Factory | Main parameters |
| --- | --- |
| `preprocessing.standard_scaler` | columns, with_mean, with_std, epsilon |
| `preprocessing.robust_scaler` | columns, quantile_min, quantile_max, with_centering, with_scaling, epsilon |
| `preprocessing.minmax_scaler` | columns, feature_range, epsilon |

The YAML is an ordered list of factory/params mappings under
`preprocessing`. Each processor fits on the training frame
produced by the previous processor; validation and test reuse
the saved state. Explicitly specify `--feature-columns` if
using `columns: features`. A list of concrete columns can
also be configured in processor params. Never scale the label
as an input feature by mistake.

```bash
mt5-preprocess-training-dataset --train splits/train.csv \
  --validation splits/validation.csv --test splits/test.csv \
  --config preprocess.yaml --feature-columns last_change smooth_price \
  --output-dir prepared --format csv
```

The output includes train, validation, test and
`preprocessing_state.json`. Saved state is part of the future
inference contract. For walk-forward work process each fold
independently, producing one state per training window.

The CLI supports CSV, Parquet (default for split/preprocessing)
and the Common training-dataset binary format. They are file
representations of the same kind of table, not a MarketStore
directory or an arbitrary NumPy array.
