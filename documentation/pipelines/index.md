# Pipelines

The pipeline engine runs a reproducible sequence of data preparation,
model training, prediction and evaluation operations. A pipeline declares
what each stage consumes and produces; the engine resolves dependencies,
executes the stages and reuses compatible cached artifacts.

The public tool is **mt5-trading-pipeline-py**. This chapter describes its
v1.1.0 interfaces, not the private pipeline specifications, research
results or trained models used during development.

## Choose an entry point

| I want to… | Start here |
| --- | --- |
| Understand stages and artifacts | [Pipeline concepts](concepts.md) |
| Run a pipeline without downloading market data | [First pipeline](workflow.md) |
| Describe a pipeline in PISL | [PISL language](pisl.md) |
| Share configuration across variants | [Reusable definitions](composition.md) |
| Generate configurations for several models | [Modelsets](modelsets.md) |
| Compile and inspect generated YAML | [Compilation](compilation.md) |
| Connect stages to market data and ML | [Data and preparation stages](data-stages.md) |
| Train or reuse an artifact and evaluate it | [Model and evaluation stages](model-stages.md) |
| Select a project and execute a definition | [Executing pipelines](execution.md) |
| Control reuse of intermediate results | [Artifacts and caching](cache.md) |
| Process large datasets | [Chunked execution](streaming.md) |
| Integrate Python code | [Python API](api.md) |
| Diagnose problems | [Troubleshooting](troubleshooting.md) |

## Where the engine fits

    MarketStore / candle files
               |
               v
       pipeline definition <--- PISL compiler
               |
      data, features, labels
               |
           dataset
               |
       training / prediction
               |
      evaluation / simulation

A pipeline is a concrete processing graph. The [orchestrator](../orchestration/index.md)
coordinates runs across configurations; [MRQL](../research/index.md)
addresses research questions. The [machine learning chapter](../machine-learning/index.md)
explains individual feature, training and fold operations independently
of the pipeline engine.

PISL is optional: the existing YAML configuration remains the engine input.
Neither PISL compilation nor a successful pipeline run is evidence of a
profitable trading strategy.
