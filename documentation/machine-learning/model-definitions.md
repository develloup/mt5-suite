# Model specifications

The Models-Py package handles declarative model definitions.
It does not fit estimators or load backend weight files. The
CLI checks a specification against schema 2.0 and semantic
pipeline graph constraints.

## Validate a neutral specification

Save as `model-check-example.yaml`. This small, independently
authored graph illustrates the specification contract only; it
does not contain a complete executable training pipeline.

```yaml
schema_version: "2.0"
id: example-definition
market:
  symbol: TESTFX
  timeframe: M1
  periods: [2025]
stages:
  - id: candles
    type: candles.build
    produces: [candles]
  - id: features
    type: features.compute
    requires: [candles]
    produces: [features]
```

```bash
mt5-model-check model-check-example.yaml
mt5-model-check model-check-example.yaml --schema-only
```

The normal check includes semantics; schema-only skips the
graph constraints. The normal success message reports model ID,
schema and number of stages. An invalid definition reports an
error and returns nonzero. JSON and YAML files are supported
(`.json`, `.yaml`, `.yml`); the validator does not directly
interpret PISL source files.

## Schema structure

| Field | Role |
| --- | --- |
| `schema_version` | Required string "2.0". |
| `id` | Required identifier; letters, digits, underscore, hyphen, period. |
| `market` | Required symbol, timeframe and periods. |
| `stages` | Nonempty list of stages. |
| `project.root` | Optional project location. |
| `metadata` | Optional metadata. |

Stages have an ID, type, optional requires and produces artifact
lists, config mapping and metadata. Market periods support year
integers/strings and the supported month/year range representations.
The model validator checks unique stage IDs, unique producers,
required artifacts, graph cycles, canonical stage uniqueness
and the contracts for model.predict, as well as when/override
conditions. A valid graph need not have executable operation
types or usable backend-specific parameters.

For `model.predict` specifically, require `model.artifact`
and the tabular input artifact, produce `predictions`, and
identify the input in `config.input`. The artifact producer
must be declared in the graph.

## Python API

```python
from mt5_trading_models.public import load_model

model = load_model("model-check-example.yaml")
print(model.id, model.schema_version, len(model.stages))
```

Use the validated specification with the
[Pipeline](../pipelines/index.md) components to resolve and execute
actual processing. Model schema 2.0 describes a definition and
must not be confused with artifact schema 2, which describes a
trained model and its companion files.

Existing production definitions are outside the release. The
format and its validation tools are reusable independently of them.
