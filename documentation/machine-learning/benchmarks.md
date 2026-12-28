# Benchmark records and comparisons

Benchmark tools record comparable model, trading and simulation
metrics together with configuration references. They do not train
a model, run a simulator or time the MarketStore.

## Create a model benchmark record

Invocation form using an existing model artifact with metadata.json
and numeric metrics.json. The benchmark reader does not load model
weights or require a canonical artifact schema, so it can also
record standalone training metrics:

```bash
mt5-create-benchmark-run --model ./canonical-model --run-id sample-a \
  --model-id example-model --symbol TESTFX --timeframe M1 \
  --output run-a.json
```

The required inputs are model directory, run-id and output path.
Optional fields include:

- `--model-id`, `--symbol`, `--timeframe`.
- `--train-period`, `--validation-period`, `--test-period`,
  `--simulation-period`.
- `--prediction-artifact`.
- `--feature-config`, `--label-config`, `--training-config`,
  `--sequence-config`, `--policy-config`, `--simulation-config`.
- Repeatable `--tag`.

Standalone trainer metrics are validation metrics; setting a test-period
field does not turn them into test metrics.

A benchmark record is only as complete as the metrics present in
the supplied artifact and experiment. Specifying a simulation
period or configuration does not execute a backtest or produce
simulation metrics.

## Choose a comparison objective

Save as `objective.yaml` for example regression benchmark runs
containing model RMSE:

```yaml
objective:
  metrics:
    - name: model.rmse
      direction: minimize
      weight: 1.0
      required: true
include_failed: false
normalize_score: true
```

```bash
mt5-compare-benchmarks --run run-a.json --run run-b.json \
  --config objective.yaml --output benchmark-comparison.json
```

Metric names use the model., trading. or simulation. namespaces.
Choose direction maximize or minimize, a nonnegative weight,
and required flag. The objective must contain unique metric names.
Optional include_failed and normalize_score control comparison
eligibility and score normalization.

The comparison writes structured rows and a winner when the
configured objective can rank suitable inputs. Compare equal
tasks, target scales, periods and coverage/cost assumptions.
The score is an experiment-specific weighted objective, not an
absolute quality measure or a strategy recommendation.
