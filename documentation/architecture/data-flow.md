# Data flow

<!-- release-review-required -->

> **Draft:** Review against the latest published stable release before publication.

The data path starts with historical source observations and ends with
independently interpretable research, training or simulation outputs. Each
step should retain sufficient information to explain how its input relates
to its output.

## 1. Source data to prepared market data

```mermaid
flowchart LR
    Provider["Provider or local archive"] --> Raw["Source data"]
    Raw --> Convert["Normalize and convert"]
    Policy["Instrument and calendar policy"] --> Convert
    Convert --> Store["Market-data store"]
    Store --> Validate["Inspect coverage and consistency"]
    Validate --> Use["Research / simulation input"]
```

Keep downloaded or imported files distinct from the store consumed by
downstream tools. Conversion prepares the common representation; it does not
make gaps disappear or make two providers' symbol definitions equivalent.

An instrument requires an identity and provider mapping. A date interval
requires a time convention. A candle requires a timeframe and boundary policy.
Without these, the same selection of dates and a similar-looking symbol name
can describe different observations.

Coverage is a property of the selected data. A day with no observed ticks
may represent a closure, missing data or another provider-specific condition.
Interpret that condition using the released availability and validation
interfaces rather than treating every absence as a holiday.

Continue with [Market Data](../market-data/index.md).

## 2. Independent research and conventional simulation

Research reads historical data and produces observations about the selected
question. It need not produce executable trading logic.

The simulator reads the prepared data and invokes an EA built for its host
interface. The EA's state, parameters and inputs influence its decisions;
the simulator determines execution according to the supported account and
market rules.

```mermaid
flowchart TD
    Store["Prepared market data"] --> Research["Research task"]
    Question["Research input"] --> Research
    Research --> Findings["Research findings"]
    Store --> Replay["Historical replay"]
    Setup["Simulation configuration"] --> Replay
    Replay --> EA["Expert Advisor"]
    EA --> Execution["Simulated execution"]
    Execution --> Results["Simulation results"]
```

These are two independent uses of the same data. The research output can
inform the design of an EA, but does not have to be a runtime input to it.
See [Research](../research/index.md) and [Trading Simulator](../simulator/index.md).

## 3. From observations to native model predictions

```mermaid
flowchart TD
    Store["Prepared historical data"] --> Features["Feature generation"]
    Store --> Labels["Label generation"]
    Features --> Dataset["Aligned dataset"]
    Labels --> Dataset
    Dataset --> Split["Temporal split"]
    Split --> Train["Training data"]
    Split --> EvalData["Evaluation data"]
    Train --> Fit["Preprocessing and model training"]
    Fit --> Artifact["Model artifact and preprocessing contract"]
    Artifact --> Eval["Model evaluation"]
    EvalData --> Eval
    Eval --> Metrics["Evaluation results"]
    Artifact --> Inference["Compatible inference runtime"]
    RuntimeInput["Runtime observations"] --> Inference
    Inference --> Prediction["Model prediction"]
    Prediction --> EA["EA policy and execution logic"]
```

The feature describes information used by a model; the label describes its
training target. They must be aligned with the intended prediction time and
horizon. In particular, labels may depend on future observations during
training, but runtime features must be constructible without those future
observations.

Training produces an artifact and its associated input requirements.
Evaluation produces evidence about performance on the chosen data. Model
inference consumes a supported artifact and runtime features. It does not
consume training labels or rerun training for each prediction.

A model prediction is not necessarily a trade instruction. The supported
inference path may incorporate decision policy, while the host EA remains
responsible for interacting with the trading execution environment.

Continue with [Machine Learning](../machine-learning/index.md) and
[Model Inference](../inference/index.md).

## 4. Coordinating multiple operations

Use a pipeline to express dependent operations within a processing job.
Use an orchestration to select or coordinate jobs and run variations.
For example, two evaluations using the same model definition and different
date intervals can be distinct runs. Their inputs and outputs must remain
identifiable so their results are not overwritten or compared under
unrecorded conditions.

See [Pipelines](../pipelines/index.md) and [Orchestration](../orchestration/index.md).

## Data and result checklist

| Boundary | Record |
| --- | --- |
| Provider to raw input | Provider, instrument, time coverage and input identity |
| Raw input to store | Conversion settings, format, timeframe and calendar |
| Store to dataset | Exact selection, feature and label configuration |
| Dataset to trained artifact | Split, training configuration and preprocessing |
| Artifact to native runtime | Model format, backend, input order and runtime version |
| Runtime to simulation result | EA identity, parameters, data range and simulator configuration |

This checklist is a workflow practice, not a claim that every released tool
automatically records every field. The component guides identify the actual
available metadata.
