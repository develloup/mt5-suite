# Reusable definitions and modules

Use templates when several experiments differ in only a few explicit
parameters. This avoids copying whole stage definitions and makes the
differences visible at the call site.

## Feature and label sets

```text
featureset history(period: int = 3) {
    previous_change = return(period: period, source: bid_close)
}

labelset targets(horizon: int = 2) {
    next_change = future_return(
        horizon: horizon, source: bid_close, normalize: return
    )
}
```

Each assigned name is a column ID. A reusable definition may use
another compatible reusable definition. Cycles, duplicate composed
IDs and incompatible stage types are errors.

Use the definitions inside the corresponding stages:

```text
stage changes {
    type: features.compute
    requires: [candles]
    produces: [features]
    features { use history(period: 5) }
}
stage target {
    type: labels.compute
    requires: [candles]
    produces: [labels]
    labels { use targets(horizon: 3) }
}
```

These are stage fragments; place them inside a complete model.
The underlying functions are the same as in explicit
`config.items` entries. Composition does not change calculation semantics.

## Model templates and instances

This complete source compiles two small feature-only configurations:

```text
module tutorial.variants

featureset history(period: int = 3) {
    previous_change = return(period: period, source: bid_close)
}

model variant(period: int = 3) {
    market {symbol: TESTFX; timeframe: M1; periods: [2025]}
    stage input {
        type: data.load
        produces: [candles]
        config: {extension: csv}
    }
    stage changes {
        type: features.compute
        requires: [candles]
        produces: [features]
        features { use history(period: period) }
    }
}

model sample_short = variant()
model sample_long = variant(period: 8)
```

Save as `variants.pisl` in the first tutorial's workspace.

```bash
mt5-compile-pisl compile variants.pisl --output-dir variants --validate-loader
```

There are two model YAML files, `sample_short.yaml` and
`sample_long.yaml`, plus the manifest. The template itself is
not an executable pipeline. The instances bind their own parameter
values; compiling the long variant does not mutate the short variant.

A `pipeline` declaration is also supported for explicit pipeline
definitions. The model terminology used here does not mean that
every generated pipeline has a trainer.

## Reusable training configuration

A `trainerconfig` can collect technical model-training settings.
The following fragment illustrates the binding structure using a
LightGBM regression trainer, not a recommended trading model:

```text
trainerconfig regression(rate: float = 0.05) {
    trainer: trainer.lightgbm
    model_id: example_regressor
    trainer_config: {
        task: {type: regression, target: next_change}
        params: {learning_rate: rate}
    }
    random_seeds: {trainer: 42}
}
```

Inside a compatible `model.train` stage use:

```text
training { use regression(rate: 0.02) }
```

The fields become normal training stage configuration. This fragment
is not sufficient to run training: supply the required data graph,
task settings and compatible trainer backend described in
[Training](../machine-learning/training.md). Do not assign the same
durable output directory to incompatible model variants.

## Split source into explicitly imported modules

Inside the tutorial project, create `modules/tutorial/shared.pisl`:

```text
module tutorial.shared

export featureset history(period: int = 3) {
    previous_change = return(period: period, source: bid_close)
}
```

Then save this entrypoint as `imported.pisl`:

```text
module tutorial.imported
import tutorial.shared as shared

model imported_example {
    market {symbol: TESTFX; timeframe: M1; periods: [2025]}
    stage input {
        type: data.load
        produces: [candles]
        config: {extension: csv}
    }
    stage changes {
        type: features.compute
        requires: [candles]
        produces: [features]
        features { use shared.history(period: 5) }
    }
}
```

```bash
mt5-compile-pisl compile imported.pisl --module-root modules \
  --output-dir imported-output --validate-loader
```

The import maps the dotted module name to the file under the declared
root. The module declaration must match the import. Only exported
symbols are accessible through the alias. Multiple module roots are
allowed; ambiguous matches and cyclic imports are errors.

## Binding rules

- An explicit argument is evaluated in the calling module.
- A template default is evaluated in the defining module.
- Unqualified references in the template resolve there as well.
- Missing, unknown and duplicate named arguments are rejected.
- Nested uses are bound per instance, not globally.

Keep each reusable definition focused on technical parameterization.
If two variants differ in more than a parameter, use separate
definitions rather than hiding distinct behavior behind a shared name.
