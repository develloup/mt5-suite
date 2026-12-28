# Architecture

<!-- release-review-required -->

> **Draft:** Review against the latest published stable release before publication.

## Architectural overview

MarketForge separates the shared market-data layer, Python research and
processing components, and native simulation and inference components. They
meet at explicit interfaces such as data formats, model artifacts,
configuration contracts and the simulator SDK.

The following diagram is a logical system view. Nodes describe roles, not
necessarily individual installed processes or features present in every
release. Solid arrows describe use or data flow; dashed arrows represent
coordination.

```mermaid
flowchart TD
    subgraph Shared["Shared data foundation"]
        Source["Historical source data"] --> CommonPy["Common Python tools"]
        CommonPy --> Store["Prepared market-data store"]
        Store --> CommonCpp["Common C++ data access"]
    end
    subgraph Python["Research and processing"]
        Research["Research"]
        Models["Model validation"]
        Pipeline["Pipeline engine"]
        Orchestrator["Orchestrator"]
        CommonPy --> Research
        CommonPy --> Pipeline
        Models --> Pipeline
        Orchestrator -. coordinates .-> Pipeline
        Pipeline --> Artifact["Model artifacts"]
    end
    subgraph Native["Native execution"]
        CommonCpp --> Sim["Simulator"]
        Artifact --> Inference["Inference runtime"]
        Inference --> EA["Expert Advisor"]
        Indicator["Indicator"] --> Sim
        EA --> Sim
        Sim --> Report["Simulation results"]
    end
    Orchestrator -. coordinates .-> Sim
```

## Four architectural responsibilities

| Area | Owns | Does not own |
| --- | --- | --- |
| Shared foundation | Market-data formats, access, normalization, shared processing contracts | Complete research or trading workflows |
| Research and processing | Questions, models, data transformations, evaluation and workflow execution | The native simulator event loop |
| Native execution | Historical replay, supported trading runtime, plugin execution and native prediction | Market-data acquisition or model training |
| Suite release controller | Assembly, version coordination, build and release verification | Runtime trading or training logic |

The two Common implementations are not interchangeable. The Python package
provides tools and integration contracts for data processing; the C++
library supplies native data access used by the simulator and native
components. Both operate at a shared data boundary rather than requiring the
simulator to invoke a Python data import on each tick.

## Control flow and data flow

A pipeline executes dependent processing stages. An orchestration coordinates
higher-level executions. Neither is the persistent market-data store.

The data flow carries observations, datasets, model artifacts and reports. The
control flow selects which operations execute, with what parameters and in
what order. A definition or job plan is therefore not equivalent to the output
produced by running it.

## Further reading

- [Data flow](data-flow.md): follow historical data into simulations and model
  workflows.
- [Components and repositories](components.md): find the implementation
  responsible for a specific function.
- [Domain-specific languages](languages.md): compare research queries, model
  specifications and orchestration definitions.
- [Runtime and workspace boundaries](runtime.md): distinguish installed
  programs, user data and native plugins.
- [Reproducibility and version compatibility](reproducibility.md): record
  the identities needed to compare executions.
