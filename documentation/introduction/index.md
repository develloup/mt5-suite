# Introduction

<!-- release-review-required -->

> **Draft:** Review against the latest published stable release before publication.

## What is MarketForge Suite?

MarketForge Suite (MT5 Suite) brings together Python tools and native C++
components for the development and evaluation of trading approaches. It
provides a common workflow from historical market observations to research,
data preparation, modelling and historical execution.

The Suite is a collection of cooperating tools rather than a single program.
The `mt5-suite` repository coordinates compatible builds and releases. The
actual data operations, simulation, research and model execution take place in
the corresponding runtime components.

## Project goals

| Goal | Practical meaning |
| --- | --- |
| Reusable market data | Prepare a common data foundation instead of maintaining separate datasets for every experiment. |
| Independent research | Examine market behaviour without requiring a trading strategy or a trained model. |
| Reproducible evaluation | Record data selection, parameters, model artifacts and execution conditions so runs can be compared. |
| Native simulation | Execute supported EA and indicator logic against historical market data in a C++ runtime. |
| Modular machine learning | Separate feature generation, dataset preparation, training, model validation and native inference. |
| Explicit automation | Describe repeatable processing and groups of runs instead of relying on undocumented manual steps. |
| Extensibility | Develop compatible components through the public runtime and SDK interfaces. |

## Who is the Suite for?

A trading-system developer may start from an Expert Advisor and focus on
simulation and compatibility. A quantitative researcher may start from an
idea, inspect historical data and compare hypotheses. A machine-learning
developer may focus on features, training and the transition from a trained
model to native predictions. A data engineer may need only market-data
acquisition and validation.

These roles share a data foundation but do not require the same software
components. Select the workflow appropriate to your task rather than
installing development dependencies unnecessarily.

## What the Suite is not

- It is not a brokerage account or a market-data vendor.
- It is not a guarantee of profitable trading. Historical results cannot
  establish future performance.
- It is not the MetaTrader 5 terminal itself. Its simulator implements a
  defined compatibility surface, not a promise of complete terminal parity.
- It is not a distribution of the project's private research, trained
  strategies or production definitions.

## Next steps

- [Features and use cases](features.md): identify the relevant tools.
- [Platforms and MetaTrader 5](platforms.md): understand the execution
  environments and compatibility boundaries.
- [Open source and licensing](licensing.md): distinguish tooling, examples,
  third-party material and private configurations.
- [Architecture](../architecture/index.md): see the component relationships.
- [Getting Started](../getting-started/index.md): proceed to installation.
