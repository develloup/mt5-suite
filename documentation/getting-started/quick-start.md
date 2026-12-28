# Quick start

<!-- release-review-required -->

> **Draft:** Review against the latest published stable release before publication.

In this example, prepare a small historical EURUSD dataset and execute a
local backtest for 2 July 2025 using the bundled demonstration EA. Keep the
example limited to a few days; it is intended to validate the toolchain,
not to establish a profitable strategy.

## Prerequisites

- The v1.1.0 native application and configured Python tools.
- An open MarketForge Terminal for the correct release.
- Connectivity to Dukascopy and sufficient storage for a small archive and
  converted store.
- The bundled `demo_ea`, or another compatible EA appropriate to the
  selected symbol.

Use the [verification guide](verification.md) to check these prerequisites.

## Choose GUI or CLI for market data

```mermaid
flowchart LR
    Start["EURUSD, 1–3 July 2025"] --> Choice{"Prepare data with"}
    Choice --> GUI["Data Manager"]
    Choice --> CLI["Download and convert CLI"]
    GUI --> Store["Verified MarketStore"]
    CLI --> Store
    Store --> Run["Demo EA backtest, 2 July"]
    Run --> Report["Inspect backtest report"]
```

Both preparation routes use the same source and prepared-storage concepts.
You only need to choose one of them.

- [Prepare data using Data Manager](quick-start-data-manager.md)
- [Prepare data using CLI commands](quick-start-cli.md)

Verify the resulting store before proceeding. The data download range
includes the days before and after the single example simulation day. It is
not a guarantee that every strategy has sufficient warm-up history.

## Run the demo backtest

Follow the [first backtest](quick-start-backtest.md) instructions for the
CLI or the native simulator GUI.

A complete local test should identify the data source, market interval, EA
binary, simulation settings and output directory. You should be able to
distinguish a missing-data error from an EA loading or simulation error.

A successful run verifies only this installation and example
configuration. It is not evidence that the demo EA can trade profitably or
that its execution matches a live brokerage account.

## Where to go next

- [Market Data](../market-data/index.md): explore other providers, instrument
  configuration, availability and MarketStore operations.
- [Trading Simulator](../simulator/index.md): configure and analyse more
  complete simulations.
- [Research](../research/index.md): investigate the available data.
- [Machine Learning](../machine-learning/index.md): generate features,
  datasets and train models.
- [Tools at a glance](toolbox.md): locate the tool for any other task.
