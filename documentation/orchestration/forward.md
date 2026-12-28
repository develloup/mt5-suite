# Forward execution with trained artifacts

The CLI can proceed from successful model-member execution to
native simulator runs for an explicitly selected forward period.
This is different from the model-free simulator-evaluation workload.

## Required context

- A model or modelset whose pipeline graph produces the expected
  durable artifacts.
- A compatible EA and inference backend.
- An execution profile referencing the artifact binding contract.
- An explicit forward period and runtime project root.
- A simulator with market data for the requested period.

Adding a forward period does not automatically make a model's
pipeline suitable for deployment.

## Reference the profile

In a model orchestration, add an execution-profile reference and
a forward mapping alongside train, validation and test:

```yaml
execution:
  profile: model_forward
periods:
  train: {from: '2024-01-01', until: '2024-09-30'}
  validation: {from: '2024-10-01', until: '2024-11-30'}
  test: {from: '2024-12-01', until: '2024-12-31'}
  forward: {from: '2025-01-01', until: '2025-01-31'}
```

The dates are illustrative. Ensure that forward data has not been
used to tune the model or thresholds. A context must resolve exactly
one forward period for the native simulator adapter.

## Example profile

Save a profile under `executions/model_forward.yaml`:

```yaml
schema_version: '1.0'
id: model_forward
ea:
  artifact: my_inference_ea.so
inference:
  backend: native_library
  artifact: runtime/inference/libmt5_inference.so
  model_binding:
    source: model_set.artifact
simulator:
  executable: "mt5sim-cpp"
  market_data:
    source: dukascopy
```

This is a contract example, not a runnable EA or a distributed
modelset. Your EA must actually support the binding inputs. Adjust
the binary paths and market settings to your environment.

The command builder supports `model.artifact` and
`model_set.artifact` binding sources. A single-model binding
requires a single compatible artifact. A modelset binding requires
the persistent modelset manifest and its associated artifact
directories.

The inference library path and model/model-set reference are passed
as EA configuration inputs; the orchestrator itself does not
implement inference. Extra `inference.config` fields are forwarded
with an inference prefix. Check the EA's real input contract rather
than assuming arbitrary parameters will be interpreted.

## Execution phases

1. Resolve the model workload and its members.
2. Execute or resume the corresponding pipelines.
3. Publish durable modelset information when complete trained
   artifacts are available.
4. Resolve the profile and model binding.
5. Construct native simulator commands and execute the forward runs.

A pending or missing artifact is not a valid inference binding.
Even an orchestrator dry run with forward inference can require
existing durable artifacts to construct the matching native command.

The v1.1.0 CLI executes the post-model native simulator phase
sequentially. The separate model-free simulator workload supports
bounded parallel scheduling.

## Forward validation versus deployment

The orchestrator Python API also exposes forward-preparation and simulation
planning helpers for more explicit programmatic workflows. These
are not separate `mt5-orchestrate` CLI subcommands. The CLI's
forward option described here is the post-model native simulator
phase.

Use [Model artifacts](../inference/artifacts.md),
[Deployment](../inference/deployment.md) and
[Simulator](../simulator/index.md) to check runtime compatibility.
A successful pipeline completion marker is not a verification
of model schema compatibility, a proof of causal feature generation,
or a claim about live trading performance.
