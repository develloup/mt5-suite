# Pipeline concepts

## Definitions, plans and runs

A definition gives the engine an ID, optional market and project context,
and a list of stages. Each stage has its own ID and a registered stage type.

| Concept | Meaning |
| --- | --- |
| Definition | Declarative YAML configuration of one concrete pipeline |
| Stage ID | Name within the pipeline used for diagnostics and rebuild options |
| Stage type | Registered operation such as `features.compute` |
| Artifact key | Logical value exchanged between stages, e.g. `features` |
| Plan | Validated dependency graph derived from the definition |
| Run | Execution of the plan with a concrete project and cache context |
| Durable artifact | Data or files retained outside the current execution |

A stage is not a shell command. The registered implementation defines
its input, output and configuration contract. Arbitrary stage names do
not register new operations.

## Describe the graph

This YAML illustrates the first two stages of the tutorial:

```yaml
id: sample
market:
  symbol: TESTFX
  timeframe: M1
  periods: [2025]
stages:
  - id: input
    type: data.load
    produces: [candles]
    config:
      extension: csv
  - id: changes
    type: features.compute
    requires: [candles]
    produces: [features]
    config:
      items:
        - id: previous_change
          factory: feature.return
          params:
            period: 1
            source: bid_close
```

The `input` stage produces the artifact named `candles`, which
`changes` consumes. The producer's stage ID is not the artifact
name. The item ID `previous_change` names a feature column, not a
stage or an artifact.

A later stage can depend on multiple producers. The engine executes
a topological order; a consumer cannot precede its producer. Independent
branches do not imply parallel execution: the standalone runner uses a
sequential executor.

Reject duplicate IDs, ambiguous producers, missing required artifacts and
cycles before starting an expensive workload. Built-in operations use
their canonical artifact keys; merely renaming a key in the graph does
not change an operation's implementation.

## Typical graphs

| Goal | Stages |
| --- | --- |
| Prepare a labeled dataset | load candles → compute features and labels → build dataset |
| Train on a fixed partition | preparation → split → preprocessing → train |
| Apply a frozen model | load artifact and input data → predict |
| Test a trading policy | predict → policy → risk → evaluate or use an appropriate replay |
| Simulate an EA | configure a simulator stage with the necessary execution context |

These are graph patterns, not universal templates. For example, a trainer
must consume the preprocessed training and validation artifacts, and a prediction
stage must declare the selected input explicitly.

## Static and dynamic checks

The PISL compiler checks the language and lowers declarations to mappings.
The YAML loader checks definition contracts, and the plan compiler resolves
registered types and dependencies. Finally, stage execution checks real
inputs such as files, table schemas, model compatibility and backend
availability.

The first three checks cannot prove that data exists, a feature is
meaningful, a hardware accelerator is available, or a backtest is
free of look-ahead bias. Test a small representative graph first.

See the [stage reference](data-stages.md) for canonical keys and the
[execution guide](execution.md) for the dry-run boundary.
