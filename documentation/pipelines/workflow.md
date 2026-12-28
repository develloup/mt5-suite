# First pipeline

This end-to-end example generates 60 artificial M1 candles, compiles a
PISL definition and builds a labeled dataset. No external data,
ML framework training, private models or strategy parameters are required.

Use an activated Python 3.12 environment containing the pipeline and
Common packages from the suite release. Run in a new disposable directory.

## 1. Create input data

```bash
mkdir pipeline-demo
cd pipeline-demo
mkdir -p data/candles
```

Save as `make_input.py`:

```python
import pandas as pd

frame = pd.DataFrame({
    "time": pd.date_range(
        "2025-07-02", periods=60, freq="min", tz="UTC"
    ),
    "bid_close": [100 + i / 10 for i in range(60)],
})
frame["bid_open"] = frame.bid_close
frame["bid_high"] = frame.bid_close + 0.1
frame["bid_low"] = frame.bid_close - 0.1
frame.to_csv(
    "data/candles/testfx_m1_2025_candles.csv", index=False
)
```

```bash
python make_input.py
```

The filename is significant: `data.load` constructs it from the
project root, symbol, timeframe, periods, name and extension. The demo
contains only bid OHLC because its two calculations need only bid close.
It is not a full simulation dataset.

## 2. Define the pipeline

Save as `demo.pisl`:

```text
module tutorial.pipeline
model sample {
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
        features {
            previous_change = return(period: 1, source: bid_close)
        }
    }
    stage target {
        type: labels.compute
        requires: [candles]
        produces: [labels]
        labels {
            next_change = future_return(horizon: 2, source: bid_close, normalize: return)
        }
    }
    stage table {
        type: dataset.build
        requires: [candles, features, labels]
        produces: [training_dataset]
        config: {
            columns: {candles: [], features: [previous_change], labels: [next_change]}
            dropna: features_and_labels
        }
    }
}
```

The input stage yields candles. Two independent branches compute
the one-bar historical return and the two-bar future return.
The final stage joins them by timestamp and drops incomplete rows.

    input (candles)
       |          |
       v          v
    changes     target
    (features)  (labels)
       |          |
       +----+-----+
            v
          table
    (training_dataset)

The final stage also directly consumes candles.

## 3. Validate and compile

```bash
mt5-compile-pisl validate demo.pisl --validate-loader
mt5-compile-pisl compile demo.pisl --output-dir generated --validate-loader
```

Expected validation message:

```text
PISL valid: 1 concrete configuration(s)
```

Generated files:

- `generated/sample.yaml` — runtime definition.
- `generated/dsl-manifest.json` — source and output provenance.

Inspect the YAML. In particular, the concise PISL function call becomes
a factory identifier and parameter mapping under `config.items`.
The compiler does not execute any of these operations.

## 4. Check the execution plan

```bash
mt5-run-pipeline generated/sample.yaml --project-root "$PWD" --dry-run
```

The plan reports the pipeline ID, project root and execution order:

```text
[OK] pipeline=sample
[OK] execution_order=input -> changes -> target -> table
[OK] project_root=...
[OK] dry_run=true
```

The explicit project root is necessary because the definition lives in
`generated/` but the candle file lives under the tutorial root.

## 5. Execute and reuse

```bash
mt5-run-pipeline generated/sample.yaml --project-root "$PWD"
mt5-run-pipeline generated/sample.yaml --project-root "$PWD"
```

For the first run in a new directory, expect:

```text
[OK] stage=input status=completed artifacts=candles cache=stored
[OK] stage=changes status=completed artifacts=features cache=stored
[OK] stage=target status=completed artifacts=labels cache=stored
[OK] stage=table status=completed artifacts=training_dataset cache=stored
[OK] status=completed
```

The second run should report `cache=hit` for all four stages, with
unchanged inputs and configuration. Intermediate results live under
`.pipeline-cache/`, not next to the generated YAML as ordinary CSV
exports.

The first candle has no previous return. The last two have no
two-bar future return. Thus the intended joined dataset has 57
complete rows. Do not treat the future return column as a feature.

## 6. Rebuild a stage

```bash
mt5-run-pipeline generated/sample.yaml --project-root "$PWD" --rebuild changes
```

This bypasses the selected stage's hit in the current run. See
[cache controls](cache.md) for the difference between rebuilding one
stage and rebuilding a suffix of the execution plan.

To experiment with a different period or label horizon, change the
PISL and compile into a fresh output directory; compilation will not
overwrite the previous generated files. Use the same project root if
you want to measure cache reuse.

## Next steps

- [Reusable definitions](composition.md) for variants.
- [MarketStore stages](data-stages.md) for real candle data.
- [Model and evaluation stages](model-stages.md) for training or frozen prediction.
- [Standalone ML tutorial](../machine-learning/workflow.md) if you need
  inspectable CSV outputs and want to learn the calculations independently.

The synthetic data is for verifying wiring only. It is not a public
strategy, a training recommendation or an investment experiment.
