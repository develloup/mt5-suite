# Machine learning commands

Use these entry points for individual stages or diagnostic work. A pipeline can coordinate stages and preserve their provenance. The required options are those without square brackets in the usage syntax. Keep train, validation and test inputs distinct, and do not assume standalone trainer output is a canonical native model artifact. See the [model artifact contract](../machine-learning/export.md).

## `mt5-generate-features`

Generate feature columns from candle input and a feature configuration.

```text
mt5-generate-features [-h] --input INPUT --config CONFIG --output
                             OUTPUT
```

See [features labels](../machine-learning/features-labels.md) for context and examples.

## `mt5-generate-labels`

Generate supervised targets using the declared label policy; these are not inference inputs.

```text
mt5-generate-labels [-h] --input INPUT --config CONFIG --output OUTPUT
```

See [features labels](../machine-learning/features-labels.md) for context and examples.

## `mt5-generate-training-dataset`

Join candle, feature and label inputs into the requested training dataset.

```text
mt5-generate-training-dataset [-h] --candles CANDLES --features
                                     FEATURES --labels LABELS --output OUTPUT
                                     [--config CONFIG]
```

See [datasets](../machine-learning/datasets.md) for context and examples.

## `mt5-split-training-dataset`

Partition an existing dataset according to its split configuration.

```text
mt5-split-training-dataset [-h] --input INPUT --config CONFIG
                                  --output-dir OUTPUT_DIR
                                  [--format {csv,parquet,bin}]
```

See [datasets](../machine-learning/datasets.md) for context and examples.

## `mt5-preprocess-training-dataset`

Fit preprocessing on training data and transform validation and test partitions using the saved state.

```text
mt5-preprocess-training-dataset [-h] --train TRAIN --validation
                                       VALIDATION --test TEST --config CONFIG
                                       --output-dir OUTPUT_DIR
                                       [--format {csv,parquet,bin}]
                                       [--feature-columns [FEATURE_COLUMNS ...]]
```

See [datasets](../machine-learning/datasets.md) for context and examples.

## `mt5-train-model`

Train a tabular model using prepared training and validation inputs and a model configuration.

```text
mt5-train-model [-h] --train TRAIN --validation VALIDATION --config
                       CONFIG --output-dir OUTPUT_DIR
                       [--preprocessing-state PREPROCESSING_STATE]
```

See [training](../machine-learning/training.md) for context and examples.

## `mt5-predict-model`

Run tabular prediction with a compatible trained model and input schema.

```text
mt5-predict-model [-h] --model MODEL --input INPUT --output OUTPUT
```

See [training](../machine-learning/training.md) for context and examples.

## `mt5-build-sequences`

Generate sequence inputs from prepared splits using the declared sequence settings.

```text
mt5-build-sequences [-h] --train TRAIN --validation VALIDATION --test
                           TEST --config CONFIG --feature-columns
                           FEATURE_COLUMNS [FEATURE_COLUMNS ...]
                           --target-column TARGET_COLUMN
                           [--expected-time-delta EXPECTED_TIME_DELTA]
                           --output-dir OUTPUT_DIR
```

See [sequences](../machine-learning/sequences.md) for context and examples.

## `mt5-train-sequence-model`

Train a compatible sequence model using its configuration and sequence partitions.

```text
mt5-train-sequence-model [-h] --train TRAIN --validation VALIDATION
                                --config CONFIG --output-dir OUTPUT_DIR
```

See [sequences](../machine-learning/sequences.md) for context and examples.

## `mt5-predict-sequence-model`

Predict using a compatible sequence model and sequence input.

```text
mt5-predict-sequence-model [-h] --model MODEL --input INPUT --output
                                  OUTPUT
```

See [sequences](../machine-learning/sequences.md) for context and examples.

## `mt5-convert-pytorch-checkpoint`

Convert a PyTorch checkpoint into the converter's supported output representation; a compatible PyTorch installation is required. Only load trusted checkpoints; serialized PyTorch inputs may execute code during loading.

```text
mt5-convert-pytorch-checkpoint [-h] --input INPUT --output OUTPUT
```

See [sequences](../machine-learning/sequences.md) for context and examples.

## `mt5-model-check`

Check a model artifact directory's contract; schema-only inspection does not prove native runtime compatibility.

```text
mt5-model-check [-h] [--schema-only] path
```

See [export](../machine-learning/export.md) for context and examples.

## `mt5-create-benchmark-run`

Create a benchmark run JSON from an existing model artifact and the selected run metadata.

```text
mt5-create-benchmark-run [-h] --model MODEL --run-id RUN_ID
                                [--model-id MODEL_ID] [--symbol SYMBOL]
                                [--timeframe TIMEFRAME]
                                [--train-period TRAIN_PERIOD]
                                [--validation-period VALIDATION_PERIOD]
                                [--test-period TEST_PERIOD]
                                [--simulation-period SIMULATION_PERIOD]
                                [--prediction-artifact PREDICTION_ARTIFACT]
                                [--feature-config FEATURE_CONFIG]
                                [--label-config LABEL_CONFIG]
                                [--training-config TRAINING_CONFIG]
                                [--sequence-config SEQUENCE_CONFIG]
                                [--policy-config POLICY_CONFIG]
                                [--simulation-config SIMULATION_CONFIG]
                                [--tag TAG] --output OUTPUT
```

See [benchmarks](../machine-learning/benchmarks.md) for context and examples.

## `mt5-compare-benchmarks`

Compare benchmark run inputs using a declared comparison configuration.

```text
mt5-compare-benchmarks [-h] --run RUN --config CONFIG --output OUTPUT
```

See [benchmarks](../machine-learning/benchmarks.md) for context and examples.
