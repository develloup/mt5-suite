# Model Inference

Model Inference in MT5 Suite v1.1.0 executes an already trained model
inside a native process. The C++23 component `mt5-inference-cpp`
provides a versioned API and compiled model backends; it does not
train models, download prices or submit orders by itself.

## Two ways to supply model inputs

```mermaid
flowchart LR
    A["Ordered float32 features"] --> B["process()"]
    C["Completed UTC bid candles"] --> D["Causal feature engine"]
    D --> B
    B --> E["Compiled model backend"]
    E --> F["Native model outputs"]
    F --> G["Optional runtime policy"]
    F --> H["Host / EA policy"]
    G --> I["Host execution"]
    H --> I
```

The vector API accepts an already prepared single feature row.
The optional completed-candle API constructs a limited set of
causal features from OHLC and evaluates the model once ready.
The same model backend handles both paths. Prediction and trade
execution are different responsibilities; prediction alone does
not cause an order.

| Task | Guide |
| --- | --- |
| Identify a library and run a minimal diagnostic | [First prediction](quick-start.md) |
| Choose the matching backend and model format | [Backends](backends.md) |
| Understand model directory compatibility | [Artifact contract](artifacts.md) |
| Integrate the native API | [Runtime API](api.md), [Vector prediction](prediction.md) |
| Provide completed candles | [Candle runtime](candles.md), [Supported native features](features.md) |
| Use or disable the built-in decision policy | [Prediction and policy](policy.md) |
| Run a model-aware simulator EA | [EA integration](integration.md) |
| Use the Windows DLL and native SDK | [Deployment](deployment.md) |
| Check data and prediction agreement | [Diagnostics and parity](parity.md) |
| Diagnose load and runtime problems | [Troubleshooting](troubleshooting.md) |

Use the [Machine Learning](../machine-learning/index.md) chapter
for upstream training and artifact creation. In particular,
Python's supported features, preprocessing and model formats
are broader than this native runtime's. Validate each artifact
against the native capabilities before replay.

The released tools do not include private trained models, research
results or the owner's private strategy configurations. The examples
use neutral inputs, a separately supplied compatible artifact or the
deterministic DUMMY test backend.
