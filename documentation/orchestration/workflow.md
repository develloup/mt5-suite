# First orchestration

This tutorial builds on the [first pipeline](../pipelines/workflow.md),
[reusable definitions](../pipelines/composition.md) and
[modelset example](../pipelines/modelsets.md).
It executes two feature-only variants on synthetic candles. No private
repository, trainer, external market dataset or native EA is needed.

Use the same tutorial workspace after generating the 60-row candle
file and compiling the two variants with the modelset appended:

```text
pipeline-demo/
  data/candles/testfx_m1_2025_candles.csv
  grouped/sample_short.yaml
  grouped/sample_long.yaml
  grouped/modelset.yaml
  grouped/dsl-manifest.json
```

Activate a Python 3.12 environment containing the compatible Common,
Pipeline and Orchestrator packages. Both `mt5-run-pipeline` and
`mt5-orchestrate` must be available on PATH.

## 1. Create your own repository structure

Run from the tutorial root:

```bash
mkdir -p models-root/models/tutorial_set
mkdir -p orchestrations-root/orchestrations orchestrations-root/executions
cp grouped/sample_short.yaml grouped/sample_long.yaml grouped/modelset.yaml models-root/models/tutorial_set/
```

These are local configuration directories, not clones of the project's
private repositories. The empty executions directory is needed by
repository discovery even when no execution profile is used.

The modelset groups two concrete PISL variants. They compute historical
returns using different periods. They deliberately have no train, split
or evaluation stage.

## 2. Define the orchestration in ORSL

Save as `experiment.orsl`:

```text
module tutorial.orchestration
experiment demo {
    schema_version: "1.0"
    model: {kind: model_set, id: tutorial_set}
    market: {symbols: [TESTFX], timeframes: [M1]}
    periods: {
        train: {from: "2025-01-01", until: "2025-06-30"},
        validation: {from: "2025-07-01", until: "2025-08-31"},
        test: {from: "2025-09-01", until: "2025-12-31"}
    }
    run: {jobs: 1, max_runs: 4}
}
```

The date ranges provide the context from which the orchestrator derives
the market-data coverage. They do not automatically add dataset split
or training stages to the models. The artificial prices only cover
60 minutes on one date, not the entire requested period.

## 3. Compile

```bash
mt5-compile-orsl validate experiment.orsl
mt5-compile-orsl compile experiment.orsl --output-dir orchestration-generated
cp orchestration-generated/demo.yaml orchestrations-root/orchestrations/demo.yaml
```

Expect `ORSL valid: 1 concrete configuration(s)` and generated YAML
plus a provenance manifest. Keep the source and manifest with your
experiment.

## 4. Resolve and inspect without running

```bash
mt5-orchestrate demo \
  --models-root "$PWD/models-root" \
  --orchestrations-root "$PWD/orchestrations-root" \
  --project-root "$PWD" \
  --artifact-root "$PWD/artifacts" --dry-run
```

The plan should contain two resolved runs and one worker:

```text
[OK] resolved_runs=2 jobs=1
[PLAN] sample_short run_id=TESTFX__M1__default__... file=...
[PLAN] sample_long run_id=TESTFX__M1__default__... file=...
[OK] model=sample_short status=dry-run ...
[OK] model=sample_long status=dry-run ...
[OK] completed=2 failed=0
```

The digest is specific to the resolved inputs and configuration.
Use the actual paths printed by the tool.

```bash
find artifacts/orchestrator/runs -name pipeline.resolved.yaml
find artifacts/orchestrator/runs -name modelset.json
```

Inspect the resolved YAML to confirm symbol, timeframe, periods and
each return feature's period. The project root points at the tutorial
data and not at the nested output directory.

## 5. Execute both members

```bash
mt5-orchestrate demo \
  --models-root "$PWD/models-root" \
  --orchestrations-root "$PWD/orchestrations-root" \
  --project-root "$PWD" --artifact-root "$PWD/artifacts"
```

Expect both members to finish with `status=completed` and the
summary `completed=2 failed=0`. Each child has its own stdout and
stderr logs.

```bash
find artifacts/orchestrator/runs -name COMPLETED
find artifacts/orchestrator/runs -name stdout.log
```

The pipeline's intermediate tabular results are managed through
its normal caching mechanism. The orchestrator does not automatically
produce a deployable modelset or model weights because these graphs
have no training stage.

## 6. Resume

```bash
mt5-orchestrate demo \
  --models-root "$PWD/models-root" \
  --orchestrations-root "$PWD/orchestrations-root" \
  --project-root "$PWD" --artifact-root "$PWD/artifacts" --resume
```

Both members should now report `status=skipped`. Resume uses the
completion marker of an existing run. This differs from a pipeline
stage cache hit: the worker need not be started at all.

## 7. Expand only what you can execute

Try `--max-runs 1 --dry-run` with the same roots; the expansion
contains two members, so the cap rejects execution. Planning files
may already have been written. A dry run selecting a second symbol
may succeed at resolution even though that symbol has no local input
file. Supply compatible candle files before performing an actual run
for that market.

Next, read [Experiments and periods](experiments.md) to understand
window generation and [Run artifacts](results.md) to understand
the distinction between completed runs and meaningful evaluations.
