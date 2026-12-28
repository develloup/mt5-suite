# Components and repositories

<!-- release-review-required -->

> **Draft:** Review against the latest published stable release before publication.

The Suite is assembled from individually maintained components. An end user
normally works with compatible installed release tools rather than checking
out all component repositories manually.

Repository names below identify ownership within the project, not current
public visibility or a guarantee of availability in a particular release.
Consult the published release manifest and downloadable assets for the actual
component inventory.

## Suite integration

| Repository | Responsibility |
| --- | --- |
| `mt5-suite` | Select compatible component versions, coordinate builds, validate the integration and distribute stable releases. |

The Suite is the entry point for installation and documentation. It does not
implement market-data replay, feature calculations or model inference itself.

## Python components

| Repository | Owns | Related guide |
| --- | --- | --- |
| `mt5-trading-common-py` | Data Manager, data acquisition, MarketStore conversion, shared processing, ML building blocks and reusable interfaces | [Market Data](../market-data/index.md), [Machine Learning](../machine-learning/index.md) |
| `mt5-trading-models-py` | Loading and validating declarative model specifications | [Machine Learning](../machine-learning/index.md) |
| `mt5-trading-research-py` | Market investigation and query execution over the shared data layer | [Research](../research/index.md) |
| `mt5-trading-pipeline-py` | Compilation or execution of model/pipeline processing plans and their artifacts | [Pipelines](../pipelines/index.md) |
| `mt5-trading-orchestrator-py` | Resolution and coordination of larger workflows and run contexts | [Orchestration](../orchestration/index.md) |

A model specification validator is not the trainer. The processing engine
uses shared operations to execute the workflow. The orchestration layer
coordinates such executions rather than reimplementing feature generation and
training.

## C++ components

| Repository | Owns | Related guide |
| --- | --- | --- |
| `mt5-trading-common-cpp` | Native market-data access, time and candle contracts | [Market Data](../market-data/index.md) |
| `mt5-simulator-cpp` | Simulation runtime, user interfaces and the native plugin SDK | [Trading Simulator](../simulator/index.md) |
| `mt5-ea-cpp` | Native Expert Advisor modules using the simulator SDK | [EA & Indicator Development](../sdk/index.md) |
| `mt5-indicator-cpp` | Native indicator modules using the simulator SDK | [EA & Indicator Development](../sdk/index.md) |
| `mt5-inference-cpp` | Native model inference interfaces and prediction runtime | [Model Inference](../inference/index.md) |

The simulator hosts compatible EA and indicator modules. These modules
do not each implement a separate simulator. Native inference has its own
runtime interface, which is consumed by a compatible integration and may
execute inside a simulator-hosted EA workflow.

## Shared contracts and dependency direction

In the diagram, an arrow points from a dependent component to a component or
contract it uses. This is a conceptual responsibility map, not an exhaustive
build/link dependency graph; optional integrations require the appropriate
released runtime.

```mermaid
flowchart LR
    Research["Research"] --> CommonPy["Common Python"]
    Pipeline["Pipeline"] --> CommonPy
    Pipeline --> Models["Model contract"]
    Orchestrator["Orchestrator"] --> Pipeline
    Orchestrator -. optional simulation .-> Simulator["Simulator"]
    Simulator --> CommonCpp["Common C++"]
    CommonPy --> Data["Shared data contract"]
    CommonCpp --> Data
    EA["EA module"] --> SDK["Simulator SDK"]
    Indicator["Indicator module"] --> SDK
    SDK --> Simulator
    EA -. optional inference .-> Inference["Inference runtime"]
```

Build dependencies, compiler and ABI requirements are determined by the
released component metadata. The logical graph above must not be used to
select unsupported versions or infer an exact installation order.

## Where to look when a task fails

| Symptom | First area to investigate |
| --- | --- |
| Download or conversion cannot supply expected history | Common Python, provider configuration, data coverage |
| Simulator cannot read an existing store | Data contract, Common C++ reader, selected source and store path |
| Model specification is rejected | Model contract or pipeline compiler/validator |
| Processing fails during a feature or training stage | Pipeline stage and corresponding shared operation |
| An experiment cannot resolve or schedule its runs | Orchestration configuration and referenced inputs |
| EA or indicator cannot load | Simulator SDK/ABI and plugin binary dependencies |
| Model cannot load in native inference | Artifact format, runtime ABI and selected backend |

See [Troubleshooting](../troubleshooting/index.md) before reporting an issue.

The private content repositories and concrete production definitions are
outside the public distribution policy. They are not required as examples for
understanding these roles. See [licensing](../introduction/licensing.md).
