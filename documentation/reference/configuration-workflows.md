# Workflow configuration

## Definition layers

| Definition | Consumer | Link |
| --- | --- | --- |
| Classic query configuration | Classic research runner | [Classic research](../research/classic.md) |
| MRQL or JSON-v2 query | Query validation/execution/discovery | [MRQL language](../research/mrql.md) |
| Study matrix | Research study runner | [Studies](../research/studies.md) |
| Feature and label definitions | Feature/label stages | [Features and labels](../machine-learning/features-labels.md) |
| Dataset, split and preprocessing definitions | Dataset preparation stages | [Datasets](../machine-learning/datasets.md) |
| Training/model definition | Training and prediction workflows | [Model definitions](../machine-learning/model-definitions.md) |
| PISL source or existing pipeline YAML | Compiler or pipeline loader | [PISL](../pipelines/pisl.md) |
| ORSL source or existing orchestration YAML | Compiler or orchestration loader | [ORSL](../orchestration/orsl.md) |
| Model artifact metadata and definitions | Prediction and native inference | [Artifact contract](../inference/artifacts.md) |

A query specifies what should be researched; a model definition specifies how inputs and training are configured; a pipeline specifies a composition of processing stages; an orchestration coordinates workloads and runs. None is automatically interchangeable with another.

## Select reusable definitions

In a user-owned repository, the released orchestration resolver supports layouts such as `orchestrations/demo.yaml`, `pipelines/ea/evaluation.yaml` and `executions/local_ea.yaml` relative to the selected root. These examples are identifiers and paths, not files included with the suite. See [repository discovery](../orchestration/repositories.md) and [model resolution](../orchestration/models.md) for expected structure and overrides.

## Validate before running

For language definitions, use the appropriate compiler or query validator with its own source path and import roots. For compiled output, use the matching runtime loader, and preserve the generated provenance manifest. Compilation success by itself does not establish that local market inputs, model packages or simulator binaries are available.

For a model, verify definition versions, ordered features, expected target and split boundaries before training; retain the fitted preprocessing state. For a pipeline, inspect resolved stage inputs, output destinations and artifact references before running. For an orchestration, resolve the model repository, execution profile, source/store and result locations first.

Use public synthetic examples from the [tutorials](../tutorials/index.md), or author your own inputs using the linked language guides. The release includes the tooling, not the project-private research, model, pipeline or orchestration definitions.
