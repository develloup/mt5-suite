# Models, modelsets and conditional resolution

## Single model or model group

A single model is a YAML file under the model repository:

```yaml
model:
  kind: model
  id: standalone.yaml
```

A modelset refers to a directory:

```yaml
model:
  kind: model_set
  id: tutorial_set
```

The runtime discovers member files from an explicit ordered manifest.
It does not infer a modelset from a directory's filenames.

```yaml
schema_version: '1.0'
kind: model_set
id: tutorial_set
members:
  - id: short
    model: sample_short.yaml
  - id: long
    model: sample_long.yaml
    when:
      timeframes:
        include: [M1]
```

Both referenced files must exist under the modelset directory;
absolute and escaping references are rejected. IDs are unique.
Each member has optional role, nonnegative weight and when condition.
The default role is its ID, and the default weight is 1.0.
These values describe modelset metadata; they do not train an
ensemble or guarantee that a specific EA combines scores in a
particular way.

PISL can generate the manifest, as shown in
[Pipeline modelsets](../pipelines/modelsets.md).

## Conditions

The orchestrator evaluates model-owned conditions against a concrete
RunContext. Supported selector keys are `symbols`, `timeframes`
and `periods`.

```yaml
when:
  symbols:
    include: [TESTFX, DEMO]
    exclude: [DEMO]
  timeframes: [M1]
  periods:
    overlap: ['2025']
```

Symbol and timeframe matching is case-insensitive. Include and
exclude lists filter the actual context. The combined condition
must match all specified selectors. Period selectors compare
overlap with the selected train, validation, test and forward periods.
An exclude overlap rejects a candidate.

No active modelset member is an error. A condition cannot replace
a check of the actual dataset's availability.

## Conditional stage entries

A technical model can condition individual configuration items:

```yaml
items:
  - id: previous_change
    factory: feature.return
    params: {period: 1, source: bid_close}
  - id: extra_change
    factory: feature.return
    params: {period: 4, source: bid_close}
    when:
      timeframes: [M1]
```

The resolver removes the nonmatching item and removes condition
metadata before handing the result to the pipeline. Inspect the
resolved YAML; the engine's graph must still have valid dependencies.
A conditional feature removal can make a downstream trainer
incompatible.

## Conditional overrides

Override entries provide a condition and a mapping patch:

```yaml
id: previous_change
factory: feature.return
params: {period: 1, source: bid_close}
overrides:
  - when:
      timeframes: [M5]
    set:
      params: {period: 3}
```

Matching patches merge recursively for nested mappings; later matching
patches take precedence over earlier ones. Values that are not
mappings are replaced. This is a technical configuration operation,
not a dynamic runtime expression over candle values.

Do not use hidden condition branches to make evaluation results
appear comparable when the underlying feature definitions differ.

## What is injected

The resolver fills the concrete symbol and timeframe, derives
market coverage years from the train/validation/test ranges and
sets the corresponding split parameters when a split stage exists.
It injects the configured project root and supported market input
settings. Durable model and evaluation output paths are configured
by the orchestrator.

Train/validation/test dates are not automatically enforced by a
model that lacks a split stage. In particular, the first orchestration's
feature-only examples operate on their complete candle input.
Likewise, a seed or variant label does not automatically rewrite
trainer parameters: configure technical training seeds explicitly.
A name alone is not a distinct technical model configuration.

Compare resolved definitions and artifacts, not just model names,
before comparing run outcomes.
