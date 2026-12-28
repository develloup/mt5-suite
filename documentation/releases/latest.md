# v1.1.0 release overview

This edition documents the complete v1.1.0 functional baseline. The
following is an overview of the functionality available in that baseline,
not a claim that every individual item was introduced in this version
relative to an earlier release.

See the [v1.1.0 GitHub release](https://github.com/develloup/mt5-suite/releases/tag/v1.1.0)
for the authoritative release record and downloadable assets, and the
[release scope](../release-scope.md) for the handbook's review status.

## Toolchain at a glance

| Tool area | User-visible functionality | Guide |
| --- | --- | --- |
| Market data management | Graphical Data Manager, provider acquisition, instrument mapping, availability and coverage diagnostics, incremental conversion and MarketStore | [Market Data](../market-data/index.md) |
| Historical execution | Native simulator GUI and CLI, market replay, Strategy Tester, charts, compatible Expert Advisors and indicators | [Trading Simulator](../simulator/index.md) |
| Research | MRQL and JSON-v2 queries, classic research, event and forward analyses, discovery and study matrices | [Research](../research/index.md) |
| Model development | Features, labels, dataset preparation, temporal splits, preprocessing, training, prediction, evaluation and benchmarks | [Machine Learning](../machine-learning/index.md) |
| Processing automation | PISL source validation and compilation, pipeline stage execution, artifacts and caching | [Pipelines](../pipelines/index.md) |
| Experiment automation | ORSL source validation and compilation, repository resolution, model/simulator workloads, execution and evaluation | [Orchestration](../orchestration/index.md) |
| Model inference | Native inference libraries, vector prediction, supported completed-candle features and SDK integration | [Model Inference](../inference/index.md) |
| User program development | C++ SDK for compatible EAs and indicators, public APIs and integration/testing guidance | [EA & Indicator Development](../sdk/index.md) |

## Distribution and installation

The release targets supported Linux x86-64 and Windows x64 environments.
Choose the corresponding installer or SDK asset from the exact published
release. Native simulation is separate from the optional managed Python
environment. The Python toolchain contains the five first-party packages;
additional backend and provider capabilities depend on the selected
supported interpreter, profile and platform.

Use [installation and requirements](../getting-started/installation.md),
[workspace setup](../getting-started/workspace.md) and
[installation verification](../getting-started/verification.md) before
starting a workflow.

## Compatibility and migration

| If you are carrying forward ... | Check before using it |
| --- | --- |
| Raw provider data | Actual registered native layout, source and symbol mapping; preserve original raw input |
| Existing prepared store | Compatible catalog/segment contract, complete backups, retained revision and candle calendar |
| Native user program | Matching simulator SDK/ABI, platform, compiler and transitive dependencies |
| Python environment | Release-specific environment and validated dependency inventory; do not copy modules between unrelated installations |
| Research query | Supported classic or MRQL/JSON-v2 schema and market context |
| Pipeline or orchestration definition | Matching loader/language contract, explicit import and runtime roots |
| Trained model | Artifact schema, framework, format, preprocessing state and ordered features |

For an incompatible experimental MarketStore, keep the old directory and
reconstruct a verified store from native data in a new location. Do not
attempt to force compatibility by modifying catalog schema identifiers.
See [MarketStore maintenance](../market-data/maintenance.md).

For release changes that replace binaries, build your own native modules
against the appropriate installed SDK where required. For models, a
compatible Python artifact is not necessarily a compatible native inference
artifact. See [native artifact contract](../inference/artifacts.md).

The [updating and uninstalling guide](../getting-started/maintenance.md)
describes the separation of program installation from user data.

## Boundaries and limitations

- Historical simulation is not live brokerage execution and does not
  guarantee identical behavior to a MetaTrader 5 terminal.
- Data coverage and source quality depend on the data provider and the
  actual selected historical archive and converted store.
- Optional libraries, provider adapters and model backends are available
  only under their corresponding supported dependency and platform contracts.
- The released SDK and language engines provide defined supported
  interfaces, not every possible MetaTrader function or model operation.
- Existing project-private strategies, trained models, concrete pipeline
  and orchestration definitions, research queries and related results are
  excluded from the public distribution. The handbook uses neutral,
  independently authored examples.

See [Troubleshooting](../troubleshooting/index.md) and the
[licensing and publication boundary](../introduction/licensing.md).

## Start working with this release

1. Install and verify the corresponding release.
2. Select a workspace and prepare a small verified historical dataset.
3. Follow the [first backtest](../getting-started/quick-start-backtest.md),
   [first research experiment](../research/workflow.md) or
   [first ML experiment](../machine-learning/workflow.md).
4. Continue with the [tutorials](../tutorials/index.md), [reference](../reference/index.md)
   and [Developer Guide](../development/index.md) for your intended task.
