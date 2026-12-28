# Model, policy and evaluation stages

Model training is optional. Forward inference can load an existing
durable model artifact rather than retrain it.

| Runtime stage type | Purpose |
| --- | --- |
| `model.train` | Fit a registered trainer and produce `model.artifact` |
| `model.load` | Validate and expose a previously saved `model.artifact` |
| `model.predict` | Apply an artifact to a declared tabular input and produce `predictions` |
| `trading.policy` | Transform predictions into `trading.intent` |
| `trading.risk` | Apply risk handling and produce `trading.decision` |
| `trading.evaluate` | Evaluate prediction/trading results; produces `evaluation` |
| `trading.policy_replay` | Evaluate the supported directional policy replay contract; produces `policy.replay` |
| `simulation.run` | Invoke the simulation adapter and produce `simulation_report` |

The presence of a type in an enumeration is not evidence that it is
registered. In particular `benchmark.create` and `benchmark.compare`
are not registered in the standalone built-in stage registry.
Use the separate documented benchmark and comparison programs.

## Training contract

A training configuration selects `trainer`, `model_id`,
`trainer_config` and `preprocessed.train` and `preprocessed.validation`. Include
`preprocessing.state` when transformations were fitted, and specify
`trainer_config.feature_columns` and task target explicitly. Configure
the market context, preprocessing, target and task consistently.
The trainer must be available in the selected Python installation.
The engine does not install arbitrary backends on demand.

When supported, accelerator selection, random seeds and input
memory budgets are technical training settings. They do not make
training deterministic on every device or ensure bounded memory.
The full [training reference](../machine-learning/training.md)
explains task and backend contracts and their limitations.

Model artifact directories normally use the configured market
and model identity under `artifacts/models`; explicit
`artifact_dir` is supported. Preserve the complete durable
artifact rather than just the backend's weights file. Do not
reuse one directory for different incompatible model identities.

## Frozen-model prediction

A minimal load stage is:

```yaml
- id: frozen
  type: model.load
  produces: [model.artifact]
  config:
    artifact_path: artifacts/my_model
```

The path is resolved relative to the project root unless absolute.
The referenced directory must already contain a compatible
ModelArtifact. The stage validates the contract and exposes the
directory without retraining.

An illustrative subsequent stage, assuming an upstream producer of
`features` and a compatible artifact, is:

```yaml
- id: forecast
  type: model.predict
  requires: [model.artifact, features]
  produces: [predictions]
  config:
    input: features
```

The input selector is mandatory and must name the declared tabular
artifact. Prediction must receive the feature schema and fitted
preprocessing expected by the model. This fragment is not a
complete model deployment specification.

See [Model artifacts](../inference/artifacts.md) and
[Prediction](../inference/prediction.md) for the corresponding
runtime and portability constraints.

## Policy and risk

A prediction describes a model output, not a broker order. A policy
maps the prediction into trading intent and risk processing can
accept, reject or modify decisions under its configured context.
The appropriate registered factory and market state must be supplied.
These operations are not a live broker connection.

A policy replay evaluates the supported replay scenario using
a binary-classification artifact with class labels [0.0, 1.0],
`split.validation`, `split.test` and `predictions`. It checks
canonical test prediction parity and uses configured target, direction
column, return column and horizon.
It is not a substitute for chronological, cost-aware tick simulation.
Do not optimize a decision threshold on the same holdout period
used for final reporting.

## Evaluation and simulation

The evaluation adapter requires `evaluator` and consumes
`predictions` and `labels` by default (configurable via
`predictions` and `ground_truth`); declare both in `requires`. It can persist
an evaluation artifact with context metadata. An evaluation stage may
operate on predictions without simulation. Record the period, split,
model identity and cost assumptions with any metric.

The simulation adapter provides integration with the simulator
backend. A runnable simulation requires compatible EA and libraries,
market data, symbol/timeframe, execution range and the appropriate
backend configuration. A valid plan does not establish that any of
those external binaries or paths exist.

See [Trading simulator](../simulator/index.md) for actual simulator
usage and [ML evaluation](../machine-learning/evaluation.md)
for interpreting metrics.

## Evaluation boundary

Separate preparation, training, validation and final test results.
The pipeline makes stages repeatable; it cannot detect every form
of research leakage or guarantee trading performance.
