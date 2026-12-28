# Your first pipeline and orchestration

This learning path automates the same operations you can perform
independently. It uses two short feature variants and a synthetic
60-candle input. There is no trainer, simulator executable or
private configuration repository involved.

## 1. Run one concrete pipeline

Create a fresh tutorial workspace and follow
[First pipeline](../pipelines/workflow.md):

1. Generate the 60-candle TESTFX file with `make_input.py`.
2. Save the independently authored `demo.pisl`.
3. Validate and compile into `generated/`.
4. Run its concrete YAML with the explicit tutorial project root.

A successful run produces `candles`, `features`, `labels`
and `training_dataset`. Run again unchanged and check the
`cache=hit` statuses. This is stage-level reuse, not reuse of
an entire completed experiment.

## 2. Define two model variants

Follow [Reusable definitions](../pipelines/composition.md) and
[Modelsets](../pipelines/modelsets.md). Save the complete
`variants.pisl` with its two concrete model instances and append
the `tutorial_set` modelset declaration.

```bash
mt5-compile-pisl compile variants.pisl --output-dir grouped --validate-loader
```

The generated bundle contains:

```text
grouped/
  sample_short.yaml
  sample_long.yaml
  modelset.yaml
  dsl-manifest.json
```

Each member contains a smaller graph (data load and historical
return calculation). The label/dataset stages from the first graph
are not implicitly added to these variants.

## 3. Create and run the orchestration

Use [First orchestration](../orchestration/workflow.md) to create
two local configuration roots, author `experiment.orsl` and compile
it. Copy the generated `demo.yaml` into
`orchestrations-root/orchestrations/demo.yaml`.

In Bash, still inside the tutorial directory:

```bash
mt5-orchestrate demo \
  --models-root "$PWD/models-root" \
  --orchestrations-root "$PWD/orchestrations-root" \
  --project-root "$PWD" --artifact-root "$PWD/artifacts" --dry-run
```

Check the actual resolved count (two members) and the resolved
YAML paths. Repeat without `--dry-run` and expect two completed
model runs. Verify the markers and logs:

```bash
find artifacts/orchestrator/runs -name COMPLETED
find artifacts/orchestrator/runs -name pipeline.resolved.yaml
find artifacts/orchestrator/runs -name modelset-evaluation.json
```

The resolved group is preparation-only and has no model training
or evaluation stage. A completed aggregate does not imply
a learned model or any measured performance.

## 4. Understand the two reuse mechanisms

| Operation | Layer | Meaning |
| --- | --- | --- |
| Re-run a concrete pipeline | Pipeline | Reuse compatible cached stage results |
| Re-run orchestration with resume | Orchestrator | Skip a previously completed member process |
| Re-run orchestration with resume and force | Orchestrator | Start the worker even if completion marker exists |
| Rebuild stages | Pipeline | Bypass selected stage cache hits |

```bash
mt5-orchestrate demo \
  --models-root "$PWD/models-root" \
  --orchestrations-root "$PWD/orchestrations-root" \
  --project-root "$PWD" --artifact-root "$PWD/artifacts" --resume
```

The two completed members should report skipped. Do not use
force as a replacement for the pipeline's stage-cache controls.

## 5. Inspect a conditional run matrix

For a separate dry-run-only exercise, override the timeframe:

```bash
mt5-orchestrate demo \
  --models-root "$PWD/models-root" \
  --orchestrations-root "$PWD/orchestrations-root" \
  --project-root "$PWD" --artifact-root "$PWD/plan-only" \
  --timeframes M1 M5 --max-runs 4 --dry-run
```

With two variants and no conditions this resolves four member
runs. Only M1 input data exists in the tutorial. Do not attempt
the M5 runs without preparing the matching data. A plan is not a
runtime data validator.

Compare the resolved definitions for each timeframe. To add
a condition, use the modelset member example in
[Models and resolution](../orchestration/models.md) and resolve
again in a separate planning directory. This demonstrates that
the source model definition owns the rule while the runtime
evaluates it against the current context.

## Apply to your own experiment

Replace the neutral input definitions and data only after
checking the plan on a small range. Use
[Experiments and periods](../orchestration/experiments.md) for
aligned chronological windows and
[Simulator workloads](../orchestration/simulator.md) for
model-free EA evaluation. For complete canonical training use
[Training and deploying your first model](machine-learning.md).

When training multiple variants or folds, verify durable model
output isolation: separate run directories do not automatically
guarantee distinct model artifact destinations in this release.
