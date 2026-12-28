# Orchestration

The **mt5-trading-orchestrator-py** package coordinates multiple concrete
pipeline runs or simulator workloads. It resolves reusable configurations
against market contexts and periods, manages execution and collects results.

This chapter describes the public interfaces of v1.1.0. The project's own
model definitions, research results, orchestration definitions and execution
profiles are private and are not distributed with the suite. All examples
here are independently authored and use synthetic data or placeholders
for user-supplied runtime artifacts.

## Choose a workflow

| Goal | Start here |
| --- | --- |
| Understand the distinction from a pipeline | [Orchestration concepts](concepts.md) |
| Run a local model group without a trainer | [First orchestration](workflow.md) |
| Arrange configuration repositories | [Repositories and roots](repositories.md) |
| Author orchestration configuration | [ORSL language](orsl.md) |
| Compile and inspect generated YAML | [Compilation](compilation.md) |
| Select models and conditional definitions | [Models and resolution](models.md) |
| Specify periods and experiment windows | [Experiments and periods](experiments.md) |
| Run an EA without a model | [Simulator workloads](simulator.md) |
| Bind trained artifacts to a simulator | [Forward execution](forward.md) |
| Control runs and parallel jobs | [Running orchestrations](execution.md) |
| Inspect persisted outputs and metrics | [Run artifacts and evaluation](results.md) |
| Integrate the Python API | [Python API](api.md) |
| Diagnose failed runs | [Troubleshooting](troubleshooting.md) |

## How the tools connect

    PISL source                 ORSL source
        |                           |
        v                           v
    Model YAML                 Orchestration YAML
        |                           |
        +----------+----------------+
                   v
             Orchestrator
              /        \
             v          v
      Pipeline runs   Simulator runs
             |          |
             +----+-----+
                  v
            Run artifacts

The [pipeline engine](../pipelines/index.md) executes one concrete
processing graph. The orchestrator owns the run matrix, model grouping,
market context, and execution profiles. [Research](../research/index.md)
and [machine learning](../machine-learning/index.md) describe the
calculations and their interpretation.

The orchestrator is a local execution coordinator, not a live broker
order router or a distributed compute cluster.
