# Application projects and interfaces

Structure your work around the artifacts you own, the released
interfaces you consume, and the data you want to keep. Avoid
modifying installed binaries, shared SDK headers and store
implementation files for normal application development.

## Choose the right interface

| Task | Released interface |
| --- | --- |
| Historical tick/candle read | Common-Py MarketStore reader or supported native reader |
| Query a research universe | MRQL and research CLI/Python API |
| Reuse feature and label calculations | Common-Py factories and dataset tools |
| Automate one processing graph | PISL/YAML and pipeline runner |
| Coordinate markets and periods | ORSL/YAML and orchestrator |
| Write event-driven native trading logic | Installed MT5Sim program SDK |
| Compute and plot a custom indicator | Indicator API and OnCalculate bridge |
| Apply a native trained model | Inference API with compatible selected backend |
| Replay and inspect results | Simulator CLI and GUI |

These are separate contracts. For example, an EA does not need
to import the Python research engine, and a research query does
not need to run an EA.

## Example user-owned directory layout

```text
my-experiment/
  native/
    CMakeLists.txt
    my_ea.cpp
    my_indicator.cpp
  python/
    analysis.py
  specifications/
    query.mrql
    training.pisl
    evaluation.orsl
  models-root/
    models/
  orchestrations-root/
    orchestrations/
    pipelines/
    executions/
  artifacts/
  reports/
```

This is an illustrative project layout, not a required new
suite repository. The model and orchestration roots follow
the actual [orchestrator discovery contract](../orchestration/repositories.md).
The native input archive and MarketStore can be outside the
project, and installed SDK files remain in their normal location.

Separate checked-in source files from generated YAML, data,
training artifacts and logs. A source tree can be portable;
resolved run configurations and artifact references may
contain machine-specific paths.

## Version and configuration identity

Record the released SDK/runtime version, Python environment,
native compiler/architecture, selected backend and data identity
with each experiment. Preserve the relevant configuration
sources and generated manifests.

If you install a new version of the suite, reconfigure your
independent project against the matching SDK rather than using
cached paths to older headers and binaries.

## Private inputs

Your own strategy logic, model weights, research queries, raw
data, and generated outputs are not automatically public.
Keep them out of public examples or issue reports unless you
intend and are permitted to share them. Use independent synthetic
fixtures to explain issues.

See [Native application development](native.md) and
[Python and DSL development](python.md) for the corresponding
interfaces.
