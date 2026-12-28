# MarketForge Suite

<!-- release-review-required -->

> **Draft:** Review against the latest published stable release before publication.

MarketForge Suite is a modular toolchain for working with historical market
data, developing and evaluating trading approaches, and integrating research
and machine-learning models with a native trading simulator.

Prepare a reusable data foundation once, investigate market behaviour, develop
a strategy, and evaluate it under repeatable simulation conditions. Each step
can be used independently; you do not have to train a model or define an
orchestration to run a backtest.

**Documentation version:** [Release scope](release-scope.md). The version in
the site header identifies the Suite baseline used by this handbook.

## What would you like to do?

| Task | Start with | What you will work towards |
| --- | --- | --- |
| Install the Suite | [Getting Started](getting-started/index.md) | A working local installation |
| Download, import or reconcile historical data | [Market Data](market-data/index.md) and [Data Manager](market-data/data-manager.md) | A validated MarketStore |
| Test a trading approach | [Trading Simulator](simulator/index.md) | A recorded historical simulation |
| Investigate market behaviour | [Research](research/index.md) | Reproducible research findings |
| Train and evaluate a model | [Machine Learning](machine-learning/index.md) | A model and its evaluation results |
| Automate processing and experiments | [Pipelines](pipelines/index.md) and [Orchestration](orchestration/index.md) | Repeatable processing and comparable runs |
| Execute model predictions in native code | [Model Inference](inference/index.md) | A compatible inference integration |
| Develop an EA or indicator | [EA & Indicator Development](sdk/index.md) | A native plugin for the simulator |

## How the toolchain fits together

```mermaid
flowchart TD
    Source["Historical market data"] --> Store["Prepared market-data store"]
    Store --> Research["Research"]
    Store --> Sim["Trading simulator"]
    Store --> Train["Feature preparation and model training"]
    Research -. informs .-> Train
    Research -. informs .-> EA["Expert Advisor"]
    Train --> Model["Trained model artifact"]
    Model --> Infer["Native inference"]
    Infer --> EA
    EA --> Sim
    Sim --> Result["Simulation and evaluation results"]
```

This is the conceptual relationship between the tool areas, not a requirement
to run every stage. A conventional Expert Advisor can be simulated without
machine learning. Research can be conducted without running a strategy.

Read the [architecture overview](architecture/index.md) for the roles of the
individual components and the boundaries between them.

## Learn or look up a detail

- [Tutorials](tutorials/index.md): follow a task from its inputs to an
  interpretable result.
- [Reference](reference/index.md): look up commands, configuration, file
  formats and terminology.
- [Troubleshooting](troubleshooting/index.md): identify whether a problem
  concerns installation, data, simulation or model execution.
- [Developer Guide](development/index.md): build, test and contribute to the
  toolchain.
- [Release Notes](releases/index.md): understand what changed in a stable
  version and whether migration is necessary.

## Project and downloads

[Stable releases](https://github.com/develloup/mt5-suite/releases/latest) ·
[Project repository](https://github.com/develloup/mt5-suite) ·
[Issue tracker](https://github.com/develloup/mt5-suite/issues)

The tooling and public handbook are separate from the author's private
research, strategies, model definitions and production experiments. See the
[licensing and publication boundary](introduction/licensing.md).
