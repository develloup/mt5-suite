# Model-free simulator workloads

Use a simulator-evaluation workload to compare an existing native EA
over named market periods without a training pipeline. The orchestrator
constructs simulator commands, schedules the runs and evaluates their
reports.

This example deliberately refers to `my_ea.so`, a placeholder for
your own compatible Linux EA. Replace it with a real built artifact
before executing. The dry-run procedure can be used without the EA.

## 1. Define three related objects

Save as `ea_review.orsl`:

```text
module tutorial.simulation

execution local_ea {
    schema_version: "1.0"
    ea: {artifact: "my_ea.so"}
    simulator {
        executable: "mt5sim-cpp"
        market_data: {source: dukascopy}
    }
}

pipeline review {
    schema_version: "1.0"
    kind: simulator_evaluation
    execution: {profile: local_ea}
    evaluation: {
        metrics: [
            initial_balance, final_balance, trades, winning_trades,
            net_profit, profit_factor, max_drawdown_percent
        ]
    }
}

orchestration ea_review {
    schema_version: "1.0"
    pipeline: {id: review}
    market: {symbols: [EURUSD], timeframes: [M5]}
    periods: {
        simulation: [
            {id: sample_july, from: "2025-07-01", until: "2025-07-31"},
            {id: sample_august, from: "2025-08-01", until: "2025-08-31"}
        ]
    }
    run: {jobs: 1, max_runs: 2}
}
```

These ranges are illustrative, not a recommended trading test.
The selected data must already exist in your MarketStore.

## 2. Generate and install the mappings

In the tutorial project:

```bash
mt5-compile-orsl compile ea_review.orsl --output-dir ea-generated
mkdir -p orchestrations-root/{orchestrations,pipelines,executions}
cp ea-generated/ea_review.orchestration.yaml orchestrations-root/orchestrations/ea_review.yaml
cp ea-generated/review.pipeline.yaml orchestrations-root/pipelines/review.yaml
cp ea-generated/local_ea.execution.yaml orchestrations-root/executions/local_ea.yaml
```

Each logical reference resolves to the corresponding file.
No model repository is required. An optional orchestration
`execution.profile` overrides the workload's default profile.

## 3. Inspect the simulator commands

```bash
mt5-orchestrate ea_review \
  --orchestrations-root "$PWD/orchestrations-root" \
  --project-root "$PWD" --artifact-root "$PWD/artifacts" --dry-run
```

Expect two planned simulator runs, one per named period, and
`[SIMULATOR] command=...` lines containing the executable,
EA path, symbol, timeframe, dates and output/log directories.

Simulation periods become the simulator's day-based
`--start DD.MM.YYYY` and `--end DD.MM.YYYY` arguments.
A precise intraday timestamp in the orchestration is not preserved
as an intraday CLI boundary by this adapter.

The command builder uses `~/.mtsim/config.toml` as its default
simulator configuration file. Inspect the resolved configuration
and actual commands before running the native simulator.

## 4. Configure the execution profile

The execution profile can contain the following technical fields:

| Section | Supported settings used by the command builder |
| --- | --- |
| `ea.artifact` | Native EA file |
| `ea.config` | EA input key/value mappings |
| `simulator.executable` | Simulator command or executable path |
| `simulator.market_data` | store_dir, source |
| `simulator.account` | balance, currency, leverage |
| `simulator.execution` | lot_size, slippage, commission_per_lot |
| `simulator.history_years` | History-year option or list of options |

A bare EA filename resolves below `--ea-root`, if supplied,
otherwise below `<project-root>/runtime/ea`. Relative paths
with directories are project-root-relative. For example:

```yaml
ea:
  artifact: my_ea.so
  config:
    ExampleInput: 3
simulator:
  executable: "mt5sim-cpp"
  market_data:
    store_dir: /path/to/MarketData
    source: dukascopy
```

This is a profile fragment. Replace the example input with a
parameter actually supported by your EA and use a real store path.

The profile does not support a pinned market-data revision for
the simulator in v1.1.0. Setting `simulator.market_data.revision`
is rejected. The model pipeline's `--revision` switch is not a
way around that limitation. Likewise, use the execution profile and
the simulator's own environment for its actual store/source
selection; do not assume model-stage overrides are applied
to the simulator command.

For multi-symbol simulation ensure the configured source has
compatible data for every requested symbol.

## 5. Run and review results

After checking the binary, config, data and EA input contract,
repeat the dry-run command without `--dry-run`.

Each simulator run has its own output directory and persisted
command. The evaluator reads `output/report.json`, retains requested
metrics and derives values where the necessary fields exist.
The comparison file collects per-run records. The derived return,
win rate and profit-per-trade require the corresponding input
metrics to be selected and valid.

A report comparison is not a combined equity curve, nor is it
a statistical guarantee of performance. Compare identical cost
settings and comparable time periods. Read the
[simulator chapter](../simulator/index.md) for native EA setup and
report semantics.

Use [Forward execution](forward.md) only if the workload requires
a previously trained model or modelset binding.
