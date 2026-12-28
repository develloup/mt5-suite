# Training and deploying your first model

This synthetic regression experiment connects the released data,
pipeline, evaluation and native inference contracts. It produces
a canonical artifact through the pipeline's `model.train` stage
rather than the older standalone trainer artifact layout.

The model is deliberately small and uses two features supported
by the native candle engine. It is not a trading strategy.

## Prerequisites

Use the released Python environment with Common, Pipeline and
the LightGBM backend installed. The native prediction step also
requires the matching production LightGBM inference library and
`mt5-inference-cli`. See [Python environment](../getting-started/python-environment.md)
and [Inference backends](../inference/backends.md).

You can perform the compilation, planning and preparation steps
without the LightGBM package. Training and prediction require it.

## 1. Prepare 180 synthetic candles

Create a fresh workspace for this model:

```bash
mkdir native-model-demo
cd native-model-demo
mkdir -p data/candles
```

Copy and run `make_candles.py` from
[First ML experiment](../machine-learning/workflow.md):

```bash
python make_candles.py
cp candles.csv data/candles/testfx_m1_2025_candles.csv
```

This uses 180 one-minute bars on July 2, 2025. Do not substitute
the shorter research or pipeline tutorial samples. The file naming
is required by the `data.load` stage.

## 2. Define a complete PISL pipeline

Save as `train.pisl`:

```text
module tutorial.train_native

model native_demo {
    market {symbol: TESTFX; timeframe: M1; periods: [2025]}
    stage candles {
        type: data.load
        produces: [candles]
        config: {extension: csv}
    }
    stage features {
        type: features.compute
        requires: [candles]
        produces: [features]
        features {
            change_3 = momentum(period: 3, source: bid_close)
            range_5 = atr(period: 5, price_side: bid)
        }
    }
    stage labels {
        type: labels.compute
        requires: [candles]
        produces: [labels]
        labels {
            next_change = future_return(
                horizon: 2, source: bid_close, normalize: return
            )
        }
    }
    stage dataset {
        type: dataset.build
        requires: [candles, features, labels]
        produces: [training_dataset]
        config: {
            columns: {
                candles: [], features: [change_3, range_5],
                labels: [next_change]
            }
            dropna: features_and_labels
        }
    }
    stage split {
        type: dataset.split
        requires: [training_dataset]
        produces: [split.train, split.validation, split.test]
        config: {
            factory: split.chronological
            params: {
                train: {from: "2025-07-02T00:00:00Z", until: "2025-07-02T00:59:00Z"},
                validation: {from: "2025-07-02T01:00:00Z", until: "2025-07-02T01:59:00Z"},
                test: {from: "2025-07-02T02:00:00Z", until: "2025-07-02T02:59:00Z"},
                purge_bars: 2
            }
        }
    }
    stage prepare {
        type: preprocessing.apply
        requires: [split.train, split.validation]
        produces: [preprocessed.train, preprocessed.validation, preprocessing.state]
        config: {
            feature_columns: [change_3, range_5]
            preprocessing: []
        }
    }
    stage train {
        type: model.train
        requires: [preprocessed.train, preprocessed.validation, preprocessing.state]
        produces: [model.artifact]
        config: {
            trainer: trainer.lightgbm
            model_id: native_demo
            artifact_dir: "artifacts/native_demo"
            accelerator: cpu
            random_seeds: {trainer: 7}
            trainer_config: {
                task: {type: regression, target: next_change}
                feature_columns: [change_3, range_5]
                params: {n_estimators: 10, num_leaves: 4, min_child_samples: 5, verbosity: -1}
                metrics: [mae, rmse]
            }
        }
    }
    stage predict {
        type: model.predict
        requires: [model.artifact, split.test]
        produces: [predictions]
        config: {input: split.test}
    }
    stage evaluate {
        type: trading.evaluate
        requires: [predictions, split.test]
        produces: [evaluation]
        config: {
            evaluator: regression
            ground_truth: split.test
            context: {
                model_id: native_demo, symbol: TESTFX, timeframe: M1,
                metadata: {ground_truth_column: next_change, target: next_change}
            }
            persist: {folder: "artifacts/evaluations"}
        }
    }
}
```

The graph computes a three-bar price change and a five-bar ATR.
The target is the normalized two-bar future return. Train and
validation are separated from test by chronological bounds;
two retained rows are purged at the end of train and validation
to prevent a two-bar target crossing their split boundaries.

The preprocessing stage deliberately has an empty transform list.
It still supplies the feature order and canonical preprocessing
state; this is the identity-preprocessing contract required by
the v1.1.0 native artifact loader. Do not substitute the fitted
scaler from the separate standalone ML tutorial.

## 3. Compile and plan

```bash
mt5-compile-pisl validate train.pisl --validate-loader
mt5-compile-pisl compile train.pisl --output-dir generated --validate-loader
mt5-run-pipeline generated/native_demo.yaml --project-root "$PWD" --dry-run
```

Expect one concrete definition and this execution order:

```text
candles -> features -> labels -> dataset -> split -> prepare -> train -> predict -> evaluate
```

Review the generated mapping and provenance manifest. If the
backend is missing, the compiler may still validate and plan
the graph; this does not establish that training is available.

### Optional: exercise preparation only

To verify the input/preparation path without fitting a model,
save as `make_preparation.py`:

```python
from pathlib import Path
import yaml

definition = yaml.safe_load(
    Path("generated/native_demo.yaml").read_text(encoding="utf-8")
)
definition["id"] = "native_demo_preparation"
definition["stages"] = [
    stage for stage in definition["stages"]
    if stage["id"] not in {"train", "predict", "evaluate"}
]
Path("generated/preparation.yaml").write_text(
    yaml.safe_dump(definition, sort_keys=False), encoding="utf-8"
)
```

```bash
python make_preparation.py
mt5-run-pipeline generated/preparation.yaml --project-root "$PWD"
```

This writes a separate derived diagnostic YAML; it does not
replace the compiled definition or its manifest. The six preparation
stages should complete. Based on the supplied 180 bars, the joined
dataset has 174 complete rows, with 54 train, 58 validation and
58 test rows after the configured purge. The first four bars
lack a complete five-bar ATR and the last two lack future labels.

The pipeline stores intermediate results in its own cache.
For file-oriented inspection use the standalone dataset tools
described in [ML datasets](../machine-learning/datasets.md); do not
depend on internal cache filenames.

## 4. Train and evaluate

With LightGBM available:

```bash
mt5-run-pipeline generated/native_demo.yaml --project-root "$PWD"
```

Expect successful stage status for training, prediction and test
evaluation, in addition to the preparation stages. The test
prediction explicitly consumes `split.test`, not a training
frame. The regression evaluator compares it with the same test
split's target column and persists an evaluation JSON.

Inspect the durable outputs:

```text
artifacts/native_demo/
  metadata.json
  definitions.json
  preprocessing_state.json
  model.txt
artifacts/evaluations/
  .../evaluation.json
```

The canonical loader checks the complete artifact layout and
feature order. Review the training metadata (validation metrics)
and the separate evaluation artifact (test metrics) independently.
The small synthetic sample is only for learning the interfaces.
Do not optimize hyperparameters based on its final test result.

A dry run is not confirmation of successful training. Stop here
if your environment lacks the selected backend or if the result
is incomplete. Do not fabricate metadata or placeholder weights.

## 5. Compare a frozen vector in Python and native inference

Use the successfully produced model directory. Save this independent
diagnostic vector, in the exact trained feature order, as `probe.csv`:

```csv
change_3,range_5
0.125,0.25
```

```bash
mt5-predict-model --model artifacts/native_demo \
  --input probe.csv --output probe-python.csv
```

Read the single prediction from the output CSV. No target column
is supplied or fitted.

On Linux set the path to the released LightGBM library (verify the
actual bundled installation location using `mt5sim-cpp --marketforge-paths`):

```bash
INFERENCE_LIB="/usr/lib/marketforge/Libraries/Inference/lightgbm/libmt5_inference.so"
mt5-inference-cli --library "$INFERENCE_LIB" --info
mt5-inference-cli --library "$INFERENCE_LIB" \
  --model "$PWD/artifacts/native_demo" --features 0.125,0.25
```

On Windows use the matching `mt5_inference.dll` and the
PowerShell or cmd.exe syntax from [First native prediction](../inference/quick-start.md).
The native model family must be LIGHTGBM. Compare the scalar native
output with `probe-python.csv`; allow appropriate numerical
tolerance and account for the CLI's printed precision. The vector
values are exactly representable in float32; general parity checks
must account for the native ABI's input rounding.

The CLI reports diagnostic policy output as well as predictions.
A regression value is not a probability or a trade instruction.
No trading should be enabled for this exercise.

## 6. Move to completed-candle inference

The selected momentum and ATR factories are in the native feature
reference, with the supplied bid candle data and identity preprocessing.
See [Completed-candle inference](../inference/candles.md) for
the native feature warm-up and timestamp contract.

A native vector check is not sufficient to validate candle-feature
parity or the integration of a model into an EA. TESTFX is an
invented instrument, and this training example has no real tick
replay data or compatible trading configuration. Create your own
authorized data and a matching market/timeframe artifact before
attempting a simulator run. The bundled inference EA's
specialized trading policy is not suitable for this regression
example; use prediction-only checks or implement your own adapter.

## Where to go next

- [Training](../machine-learning/training.md) for backend options.
- [Canonical export](../machine-learning/export.md) for schema boundaries.
- [Inference API](../inference/api.md) and [Vector prediction](../inference/prediction.md)
  for creating your own C++ inference consumer.
- [EA integration](../inference/integration.md) for compatible artifacts and
  prediction-only traces.

This example deliberately avoids the project's private models,
research hypotheses and strategy rules.
