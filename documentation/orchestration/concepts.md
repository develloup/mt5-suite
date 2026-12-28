# Orchestration concepts

## One definition, multiple concrete runs

A reusable pipeline defines stages, their inputs and outputs. A model
orchestration tells the runtime which pipeline definitions to resolve,
for which market, over which periods. The resolved definition is passed
to the existing pipeline CLI.

| Concept | Meaning |
| --- | --- |
| Model | Reusable technical pipeline definition |
| Modelset | Explicit ordered collection of model definitions |
| Orchestration | Selection of a workload, markets, periods and run policy |
| RunContext | Concrete symbol, timeframe, periods, variant, seed and tags |
| Execution profile | EA, optional inference binding and simulator configuration |
| Simulator workload | Model-free simulator evaluation with a profile and periods |
| Resolved pipeline | Concrete YAML with conditional definitions and context resolved |
| Run ID | Identity used to organize related outputs |

The word “model” in the repository contract refers to a reusable
pipeline definition, not necessarily a trained model artifact. A
preparation-only pipeline can also be coordinated.

## Two workload types

| | Model workload | Simulator-evaluation workload |
| --- | --- | --- |
| Selection | `model.id` | `pipeline.id` |
| Definition root | Model repository | Orchestration repository |
| Periods | train, validation, test, optional forward or experiment | simulation or forward |
| Worker | `mt5-run-pipeline` | `mt5sim-cpp` or configured simulator |
| Trained model required | Only if the selected graph needs one | No; profile must not require inference |
| Result | Per-member pipeline outputs | Per-period simulator reports |

The workload called a pipeline in the orchestration repository is
not the same schema as a PISL model pipeline. The former selects a
simulator evaluation profile; the latter contains stages.

## Expansion and resolution

Suppose an orchestration selects two symbols, two timeframes and
a modelset with two members. With one explicit period context and
no conditional exclusions, there are four market contexts and eight
member runs. Conditions may reduce this count. Experiment windows
and variants can increase it.

The orchestrator resolves each member for its context:

1. Select the active modelset members.
2. Load each technical model definition.
3. Inject market, available runtime inputs and precise split ranges.
4. Apply model-owned conditions and overrides.
5. Assign run IDs, directories and durable artifact paths.
6. Write resolved YAML and run metadata.
7. Invoke the worker or report a dry-run plan.

A dry run performs preparation and writes planning files, but it does
not execute training or replay. It is not the same as a pipeline
dry-run that checks the stage dependency graph.

## Scheduling

The model orchestrator starts local child processes with the
configured maximum number of workers. A single pipeline executes
its own stages sequentially. The scheduling unit is a resolved
member run, not an individual stage.

Resource needs add up across workers. More jobs can increase
contention for GPU memory, CPU, filesystem bandwidth and caches.
Measure one representative run before increasing the worker count.

Review [Execution](execution.md) for resume, force, failure handling
and expansion limits.
