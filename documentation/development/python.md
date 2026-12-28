# Python and DSL development

Use the matching released Python environment to develop applications
that read market data, run research, prepare datasets, train models
and automate experiments. Prefer a supported CLI or public API
when no custom runtime implementation is needed.

## Choose the level of integration

| Level | Example | Benefit |
| --- | --- | --- |
| Command-line script | Run conversion and MRQL commands | Explicit commands and output files |
| Python API | Read a MarketStore range and evaluate a query | Programmatic inspection and composition |
| PISL | Declare a repeatable preparation and training pipeline | Technical graph and reproducible configuration |
| ORSL | Select markets, periods and workload | Resolve and schedule many concrete runs |
| Custom Python operation | Programmatically register a pipeline stage | Extend your application where standard operations are insufficient |

Using the Python API is not the same as editing the library
internals. A custom stage factory is registered in the application's
own plan compiler context; the stock CLI does not infer a new
implementation from an unknown stage type in YAML.

## Start with one reproducible input

Follow [MarketStore access](../market-data/access.md) for indexed
read-only access. Keep the chosen source, symbol, timeframe,
calendar and retained data revision visible in your configuration.
Test on a bounded range, rather than materializing an entire
store for a small calculation.

[Research Python API](../research/python-api.md) explains how
to use the research interfaces. MRQL validates a question and
runs the research engine; it does not execute arbitrary
Python code embedded in its source.

## Isolate your calculations

Use the feature/label and dataset tools with explicit factory
identifiers and ordered feature lists. Verify the timestamp and
lookback contracts on known fixtures. Fit preprocessing only on
the training subset and retain the state together with the model.
Keep labels separate from observable features.

Canonical model artifacts come from compatible model workflows,
including the pipeline training stage. Do not assume the standalone
trainer's output is directly interchangeable with the canonical
predictor's required schema.

## Combine definitions and code

PISL and ORSL are compiled source formats for existing runtime
mappings. Use the compiler result to inspect and review each
concrete workload. The source manifest records the generated
outputs; it does not verify the actual market-data coverage or
training result.

Application code can call the pipeline plan compiler and
executor explicitly or use the orchestrator's context preparation
and execution APIs. The application is responsible for controlling
its own resource use and output isolation. The stock CLI enforces
some controls that direct API usage does not automatically apply.

## API and language references

- [Research Python API](../research/python-api.md).
- [ML features and labels](../machine-learning/features-labels.md).
- [PISL language](../pipelines/pisl.md) and [Pipeline Python API](../pipelines/api.md).
- [ORSL language](../orchestration/orsl.md)
  and [Orchestrator Python API](../orchestration/api.md).

Use the [automation tutorial](../tutorials/automation.md) to
combine the two languages without relying on private configuration
repositories, and the [model tutorial](../tutorials/machine-learning.md)
to create your own compatible prediction artifact.
