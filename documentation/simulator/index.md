# Trading Simulator

<!-- release-review-required -->

> **Draft:** Review against the latest published stable release before publication.

Replay historical market observations locally with the MarketForge Simulator.
The graphical application (`mt5sim-gui`) and command-line backtester
(`mt5sim-cpp`) use the native C++ simulation runtime and prepared
[MarketStore](../market-data/marketstore.md) data.

This is a historical simulator, not a connection to a live broker or an
installation of the MetaTrader 5 terminal. A native program can place
simulated orders and read the virtual account. Running a test does not
submit real orders to a broker through the simulator's trade interface.

## Choose a workflow

| Goal | Start here |
| --- | --- |
| Explore historical prices and watch ticks arrive | [Market Watch and replay](market-watch.md) |
| Run a native EA interactively | [Graphical user interface](gui.md) and [Strategy Tester](strategy-tester.md) |
| Inspect an indicator in a chart | [Chart and indicators](charts.md) |
| Reproduce an EA backtest in a shell | [Command-line interface](cli.md) |
| Configure defaults, paths and provider selection | [Simulator configuration](configuration.md) |
| Compare settings and test a separate period | [Inputs and optimization](optimization.md) |
| Understand event time, history and candle formation | [Backtesting and tick replay](backtesting.md) |
| Understand account and order execution | [Account and trading model](trading.md) |
| Load native libraries and inference dependencies | [Native programs](programs.md) |
| Interpret reports and export results | [Results and compatibility](results.md) |
| Diagnose an unexpected result | [Troubleshooting](troubleshooting.md) |

## What is needed?

- A matching native installation of the Suite and its Common runtime.
- An indexed MarketStore with the selected symbol, ticks and candle history.
- A compatible compiled native Expert Advisor (EA) or indicator for
  program-driven workflows.
- A destination for results and, optionally, log files.
- Correct provider, calendar, account and symbol specification.

The [Getting Started tutorial](../getting-started/quick-start-backtest.md)
uses the bundled DemoEA. The simulator does not execute MetaTrader EX5 or
MQL5 source files directly. The [SDK chapter](../sdk/index.md) covers
creating native programs.

## Two ways of using the graphical application

```mermaid
flowchart LR
    Store["MarketStore"] --> Watch["Market Watch"]
    Store --> Tester["Strategy Tester"]
    Watch --> Chart["Historical chart / replay"]
    Tester --> Runtime["Native program and simulated account"]
    Runtime --> Report["Backtest and forward results"]
    Store --> CLI["CLI run"]
    CLI --> Report
```

Market Watch is for opening a chart at a historical date and replaying
observations, optionally with chart programs. Strategy Tester configures
a bounded run with a defined account and result artifacts. These workflows
have separate replay controls. The GUI prevents conflicting chart replay
and tester runs.

Use the CLI when an unattended, repeatable EA run is needed. It has no
stand-alone indicator test or built-in optimization sweep; the GUI provides
those workflows. Use the same effective settings for any comparison.
