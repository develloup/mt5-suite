# Model training

Training uses explicit features and a target from a prepared
training and validation dataset. The standalone tabular trainer
delegates to Common-Py adapters for the selected framework.
Python backend dependencies are required in addition to the tools.

## Backend and task selection

| Factory | Family | Model file written by standalone trainer |
| --- | --- | --- |
| `trainer.lightgbm` | LightGBM tree ensemble | model.txt |
| `trainer.xgboost` | XGBoost tree ensemble | model.json |
| `trainer.catboost` | CatBoost tree ensemble | model.cbm |
| `trainer.pytorch_tabular` | PyTorch dense neural network | model.pt |

The supported task names are `regression`,
`binary_classification` and `multiclass_classification`.
Multiclass requires `num_classes >= 2`. Choose a target compatible
with the task and inspect its class values/distribution. Classification
adapters encode labels for training and record original class order
where supported; do not assume negative and positive labels map
directly to probability column numbers.

## Synthetic tabular training

From the [tutorial](workflow.md), save as `train.yaml`:

```yaml
task:
  type: regression
  target: next_change
features: [last_change, smooth_price]
trainer:
  factory: trainer.lightgbm
  params:
    n_estimators: 10
    num_leaves: 4
    min_child_samples: 5
    random_state: 7
    verbosity: -1
metrics: [mae, rmse]
```

```bash
mt5-train-model --train prepared/train.csv \
  --validation prepared/validation.csv --config train.yaml \
  --preprocessing-state prepared/preprocessing_state.json \
  --output-dir tabular-demo
```

This command requires LightGBM and performs a small regression
fit on artificial data. It does not evaluate the test file. The
chosen parameters are for exercising the interface, not production
model settings. Use a new directory for each training run.

Trainer params for tree frameworks are passed to their respective
library constructors. PyTorch tabular accepts hidden_sizes,
dropout, epochs, batch_size, learning_rate, weight_decay and
device (auto chooses CUDA if available, otherwise CPU).
For PyTorch sequence training see [sequence models](sequences.md).

## Training configuration

| Setting | Meaning |
| --- | --- |
| `task.type`, `task.target` | Task family and target column. |
| `task.num_classes` | Required for multiclass task. |
| `features` | Nonempty ordered feature names. |
| `trainer.factory`, `trainer.params` | Backend and constructor/training settings. |
| `metrics` | Optional list; otherwise task defaults. |
| `class_weight` | Optional class weighting, backend/task dependent. |
| `sample_weight_column` | Optional column read for train and validation weights. |
| `early_stopping.enabled`, `early_stopping.patience` | Validation-driven early stopping, where supported. |

Features must be present in both frames with no duplicates.
Inspect numeric values, target types and class balance and use
weights only with a backend that supports them. A backend may
reject options that have no meaning for its chosen task.

The CLI reports validation metrics and best iteration where
available. Standalone tabular training saves metadata.json,
metrics.json, feature_importance.json and the backend model file.
If given a preprocessing state file, it copies that state alongside
the artifact. Tree feature importance is not proof of causal
explanatory power.

## Artifact compatibility in this release

The standalone trainer writes an older, smaller metadata layout.
It does not generate canonical definitions.json and artifact
schema/provenance metadata. The standalone predictor loads the
canonical artifact contract. Consequently, a successful standalone
fit **does not directly produce a directory accepted by the
current predictor**.

Use the canonical training stage in the [Pipeline](../pipelines/index.md)
workflow when producing artifacts for deployment and prediction.
Do not invent missing metadata or copy unrelated preprocessing
state to make a load succeed. See [model export](export.md).
