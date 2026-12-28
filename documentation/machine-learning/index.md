# Machine Learning

Machine Learning in MT5 Suite v1.1.0 provides reusable operations
for turning candle data into model inputs, training and evaluating
models, and preparing artifacts for later inference. The tools
are distributed independently of the private production models.

## Workflow

```mermaid
flowchart LR
    C["Candle data"] --> F["Features"]
    C --> L["Labels"]
    F --> D["Joined dataset"]
    L --> D
    D --> S["Time-based splits"]
    S --> P["Fit preprocessing on train"]
    P --> T["Train / validate"]
    P --> Q["Optional sequences"]
    Q --> T
    T --> A["Model artifact"]
    A --> E["Prediction / evaluation"]
    E --> I["Inference / simulation"]
```

| Task | Start here |
| --- | --- |
| Learn the tools using synthetic candles | [First experiment](workflow.md) |
| Define inputs and target variables | [Features and labels](features-labels.md), [Feature reference](feature-reference.md) |
| Assemble, split and normalize datasets | [Datasets and preprocessing](datasets.md) |
| Train tree ensembles or tabular neural networks | [Model training](training.md) |
| Construct and train sequences | [Sequence models](sequences.md) |
| Run compatible prediction and evaluation | [Evaluation and predictions](evaluation.md) |
| Understand model definition files | [Model specifications](model-definitions.md) |
| Run specialized research folds and export signals | [ML fold workflows](folds.md) |
| Record and compare experiments | [Benchmarks](benchmarks.md) |
| Prepare artifacts for runtime consumption | [Model export and deployment](export.md) |
| Look up individual commands | [ML CLI](cli.md) |

Common-Py provides the standalone data and training operations;
Models-Py validates model specifications; Pipeline-Py integrates
operations and creates canonical model artifacts. The
[Research](../research/index.md) chapter describes statistical
investigation of historical markets. The
[Model Inference](../inference/index.md) chapter covers native
runtime consumption separately.

The standalone trainers and the canonical artifact loader have
different output/input contracts in this release. Read the
[artifact compatibility note](export.md) before chaining a trainer
directly to a predictor.

Install the [Python environment](../getting-started/python-environment.md)
with the dependencies appropriate to your selected backend.
No existing production model, training dataset, private pipeline,
or trading signal is provided by this documentation.
