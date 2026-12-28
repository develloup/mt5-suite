# Features and use cases

<!-- release-review-required -->

> **Draft:** Review against the latest published stable release before publication.

The Suite separates the problem of obtaining historical data from the
problems of analysing it, training models and executing trading logic. The
workflow below helps you select the tools you need. Exact capabilities,
formats and platform support are release-dependent; consult the corresponding
guide for the version described in the [release scope](../release-scope.md).

## 1. Prepare historical market data

**Use this when:** you need a consistent dataset for one or more research or
simulation tasks.

Market-data tools acquire or import observations from supported providers,
inspect their coverage and convert them into a common storage representation.
Tick data represent observations at particular instants; candle data aggregate
observations into time intervals. Retain the source identity and calendar
policy when preparing either kind of data.

| Input | Processing | Result |
| --- | --- | --- |
| Provider data or an authorized local archive | Import or download | Source data |
| Source data, instrument and timeframes | Conversion and aggregation | Prepared tick/candle data |
| Prepared data and expected date range | Coverage and consistency checks | Validated input for downstream tasks |

Choose the graphical [Data Manager](../getting-started/quick-start-data-manager.md)
or the [command-line workflow](../getting-started/quick-start-cli.md) to
prepare the v1.1.0 MarketStore. A trained model and a running MetaTrader
terminal are not prerequisites for using existing, compatible local data.
See [Market Data](../market-data/index.md) for the full guide.

## 2. Run a historical trading simulation

**Use this when:** you have an EA and want to understand its behaviour on a
specified market-data interval.

Select the instrument, timeframe, historical range and matching EA binary.
The simulator consumes prepared data and supplies the supported trading and
market-data environment to the EA. Inspect the resulting orders, trades,
account state and available reports rather than comparing profit figures
without context.

For example, a neutral demonstration EA that records each completed candle
can be used to inspect replay and callback behaviour without implementing a
trading rule.

Proceed to [Trading Simulator](../simulator/index.md). If you need to build
the EA first, visit [EA & Indicator Development](../sdk/index.md).

## 3. Investigate market behaviour

**Use this when:** you want to explore a historical question before committing
to trading logic or a model design.

Research consumes historical observations and produces findings that can be
inspected and reproduced. A neutral question might compare the number of
available candles across two equal-length date windows. This produces a data
quality observation, not a trading signal.

Define the question, choose the data and interval, execute the investigation
and preserve its parameters and outcomes. Only then decide whether the
findings justify a more focused feature or strategy investigation.

Proceed to [Research](../research/index.md). Research is useful without
training a model or placing any simulated orders.

## 4. Train and evaluate a model

**Use this when:** you want to study a prediction problem using historical
observations.

Build a dataset from aligned features and labels. Keep time ordering and the
information available at prediction time explicit, split the data, fit the
model, evaluate it on held-out data and retain the preprocessing contract.

A neutral learning example can use a synthetic time series to demonstrate
dataset preparation and a train/test split. It need not expose or implement
an existing trading strategy.

Proceed to [Machine Learning](../machine-learning/index.md). Model
predictions are not themselves a complete execution strategy.

## 5. Automate your processing

**Use a pipeline when:** a single processing workflow contains dependent
steps, for example preparing data, generating a dataset and training a model.

**Use an orchestration when:** you want to coordinate complete jobs or repeat
a workflow across variations such as different historical intervals. The
orchestration is responsible for coordinating runs; model-specific computation
remains in the underlying tool.

| Need | Relevant tool area |
| --- | --- |
| Repeat one dependent processing sequence | [Pipelines](../pipelines/index.md) |
| Coordinate multiple independent evaluation runs | [Orchestration](../orchestration/index.md) |
| Inspect or compare run results | Relevant evaluation and result interfaces |

For a single straightforward operation, a direct command-line tool can be
the simpler choice.

## 6. Deploy a trained model for native inference

**Use this when:** a trained model must produce predictions in a native
runtime rather than only in a Python analysis.

Select a model artifact supported by the native inference runtime. Verify
feature order, preprocessing, artifact format and backend compatibility.
Connect the inference output to the EA's decision and execution logic, then
test with known inputs and a historical simulation.

Proceed to [Model Inference](../inference/index.md). The inference runtime
does not replace the training workflow or guarantee the performance of a
strategy.

## 7. Extend the simulator

**Use this when:** you want to implement or port an EA or an indicator.

Develop a module against the SDK supplied for your simulator version. An EA
receives lifecycle and market events; an indicator calculates values for
consumption or presentation. Both must respect the host's supported API and
binary interface.

Start with a minimal module that does not trade, confirm initialization and
data access, then introduce the required application logic.

Proceed to [EA & Indicator Development](../sdk/index.md).
