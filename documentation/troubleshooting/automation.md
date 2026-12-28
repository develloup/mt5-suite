# Diagnosing pipelines and orchestrations

## Start with the smallest reproducible workload

PISL source validation, pipeline graph planning, ORSL compilation, orchestration context expansion, execution and artifact evaluation are distinct operations. A successful outer step does not prove that the inner operation ran.

| Where it failed | Inspect first |
| --- | --- |
| PISL source | Syntax, typed definitions, import roots and exported concrete model/modelset |
| Pipeline graph | Stage types, unique producers, required artifacts and project root |
| Stage execution | First failed stage ID, input data, model backend and output location |
| ORSL source | Declaration type, imports, generated YAML and loader checks |
| Orchestration plan | Models/workloads/profile roots, variants, symbols, timeframes and periods |
| Child execution | Actual resolved YAML or simulator command, child exit status/logs |
| Evaluation | Selected output keys, run identity and required completed artifacts |

## Pipeline: isolate compilation, plan and execution

Use your own valid file and a fresh output directory; see [first pipeline](../pipelines/workflow.md) for an independently authored sample.

```bash
mt5-compile-pisl validate demo.pisl
mt5-compile-pisl validate demo.pisl --validate-loader
mt5-compile-pisl compile demo.pisl --output-dir generated-check
```

If dependencies are imported, include the correct `--module-root` arguments. Inspect produced filenames and manifest. For a concrete generated YAML file, replace the example filename with the actual one:

```bash
mt5-run-pipeline generated-check/sample.yaml --project-root "$PWD" --dry-run
```

A dry-run checks resolution and plan; it does not download data, train a model or execute a simulator. It cannot establish that all referenced external artifacts exist at the moment of execution.

| Symptom | Next inspection |
| --- | --- |
| Import not found | Root and matching declared module, alias/export |
| Destination already contains generated files | Use a fresh output directory; keep previous manifest |
| Unknown stage | Released runtime registry and stage-specific configuration |
| Missing/cyclic dependency | Each required artifact's unique producer and dependency ordering |
| No input candles | Store path, source/revision, symbol, timeframe, period |
| Failed model stage | Input schema and compatible backend; use [ML diagnosis](machine-learning.md) |
| Streaming join/context failure | Time alignment, chunk context and supported stages; compare full-frame execution |

After the plan succeeds, execute only the smallest viable workflow. Capture stage ID and first error; avoid editing generated mappings blindly rather than correcting the originating definition.

## Cache versus execution

Pipeline cache reuse is based on stage context and artifact/input identity. A cache hit is not a fresh stage result. Orchestration resume, by contrast, can skip an entire completed run.

| Observation | Action |
| --- | --- |
| Unexpected cache miss | Inspect input changes, data revision, stage configuration and dependency hashes |
| Suspicious cache hit | Verify provenance and use a controlled cache bypass |
| Run skipped before stages | Inspect orchestration resume policy and completion markers |
| Force selected but stage still says cache hit | Force overrides run reuse, not every stage cache |

For one controlled pipeline test using known inputs:

```bash
mt5-run-pipeline generated-check/sample.yaml --project-root "$PWD" --no-cache
```

This bypasses existing cache hits; it does not delete the cache. Use `--rebuild STAGE` or `--rebuild-from STAGE` for narrower tests when appropriate. Keep configuration and data identity constant. See [pipeline execution](../pipelines/execution.md) and [artifacts and caching](../pipelines/cache.md).

## Orchestration: inspect the concrete plan

Start with your own ORSL configuration; validate with default loader checks and compile into a fresh output destination using [ORSL compilation](../orchestration/compilation.md). For resolved YAML, choose actual roots and a new artifact location:

```bash
mt5-orchestrate --config ./demo.orchestration.yaml \
  --models-root ./MyModels --orchestrations-root ./MyOrchestrations \
  --project-root "$PWD" --artifact-root ./diagnostic-runs \
  --jobs 1 --dry-run
```

Paths are illustrative. Reduce the configuration to one market/period/member before planning; use explicit supported overrides as needed. Inspect expanded workload count and run IDs. Do not increase the maximum-run cap simply to remove a planning error.

| Evidence | Check |
| --- | --- |
| Repository missing | Actual root layout and resolved file paths |
| No active modelset members | Member conditions and selected context |
| Unexpected number of members/runs | Symbols × timeframe × periods × variants and active members |
| Pipeline resolved but child fails | `pipeline.resolved.yaml`, actual child environment and input artifacts |
| Simulator child fails | `simulator.command.json`, executable, EA/library paths, market data and report |
| Run incomplete | `run.json`, child stdout/stderr and status marker |
| Aggregate lacks metrics | Required completed evaluations and correct member associations |

A dry run may write plan artifacts but does not execute workload stages. Review actual resolved output rather than guessing from the source definition.

## Retry one child before the whole experiment

For a model workload, independently dry-run the concrete resolved pipeline, using its correct project root. For simulation, reproduce the recorded command on a short known interval using a new output directory. Only after resolving the smallest failing case repeat the orchestration; use single-job execution to simplify diagnosis.

Check the selected resume/force options. A retained successful member may legitimately be skipped; a failing member must be diagnosed from its own logs. See [orchestration execution](../orchestration/execution.md), [results](../orchestration/results.md), [pipeline troubleshooting](../pipelines/troubleshooting.md) and [orchestration troubleshooting](../orchestration/troubleshooting.md).

## Compare results safely

Compare the effective plan, child inputs, provenance, source revision, configuration and execution settings. Use appropriate evaluation contracts; don't replace missing metrics with zeros. An incomplete aggregate is not equivalent to a fully completed experiment.
