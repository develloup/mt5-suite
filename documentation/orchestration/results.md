# Run artifacts and evaluation

The orchestration runtime separates execution records from durable
model outputs. Preserve both when reproducing or auditing a run.

## Run layout

A grouped model workload normally creates:

```text
<artifact-root>/orchestrator/runs/
  <modelset>/<symbol>/<timeframe>/<run-id>/
    modelset.json
    modelset-evaluation.json
    <member>/
      pipeline.resolved.yaml
      run.json
      stdout.log
      stderr.log
      COMPLETED
```

The directory names use normalized path components. The modelset's
members share the group run ID but each has a distinct directory.

| File | Meaning |
| --- | --- |
| `pipeline.resolved.yaml` | Concrete technical definition |
| `run.json` | Member identity, source file, context, command and artifact reference |
| `modelset.json` in run directory | Resolved ordered member manifest |
| `stdout.log`, `stderr.log` | Child process output |
| `RUNNING` | Execution in progress marker |
| `COMPLETED` | Child completed successfully |
| `FAILED` | Failure marker |
| `CANCELLED` | Cancellation marker |
| `modelset-evaluation.json` | Per-member evaluation association and aggregate status |

Planning files may exist without execution markers. A successful
resume can keep existing logs and completion markers.

## Run identities

The automatic model run ID contains symbol, timeframe, variant
and a digest of the resolved grouped technical definitions.
Runtime output paths injected after ID calculation do not determine
that ID. Do not assume it also hashes every external dependency or
all mutable source file contents. The context seed and tags alone
do not change the digest; the exact split settings contribute only
when present in the resolved definition. Contexts that resolve to
identical definitions can share a run ID. Check planning output for
collisions before parallel execution.

The model-free simulator run identity additionally uses the
profile, period identity and exact EA binary SHA-256 if the binary
is available. A missing binary can still appear in a dry-run plan.

Avoid overriding a generated ID unless you control the collision
risk. For model workloads `--run-id` is scoped to one context,
which can have multiple member runs. A simulator workload requires
one resolved simulator run.

## Durable models

When a model group produces complete valid model artifacts,
the orchestrator can publish a separate persistent modelset
manifest pointing to the member artifact directories.
This is not the same JSON file as the planning manifest in
the run directory.

Training stages can receive explicit durable output directories.
The default persistent modelset layout is
`<artifact-root>/models/<modelset>/<symbol>/<timeframe>/<market-period>/<member>`.
Unlike execution records, this path is **not** qualified by the run ID.
Two folds or variants with the same market coverage can therefore target
the same durable model directory. Use separate model IDs or artifact
roots, and run such experiments separately when necessary. Do not run
competing writes to the same directory; archive the complete model
directories before a subsequent experiment can replace them. A feature-only run like the tutorial
does not produce a deployable modelset.

The modelset's ordering and role/weight metadata are preserved;
deployment semantics belong to the inference consumer.

## Modelset evaluations

For models that persist evaluations, the collector looks in the
artifact root's evaluations tree and associates a compatible result
using model ID, market/period context and recorded run/member
identity. A legacy evaluation without identity may require additional
matching against stdout metrics. Ambiguous candidates are not silently
chosen arbitrarily.

| Member evaluation status | Meaning |
| --- | --- |
| not_configured | No required evaluation stage |
| available | Matching persisted evaluation found |
| missing | Required evaluation not found |
| ambiguous | More than one candidate could not be resolved |

The aggregate status is failed for failed members, incomplete
for missing or ambiguous required evaluations, and completed otherwise.
Completed does not imply a metric was computed: preparation-only
members can have `not_configured`.

## Experiment evaluation

After successful model experiment execution the orchestrator can
write:

```text
<artifact-root>/orchestrator/experiments/<orchestration-id>/
  experiment-evaluation.json
```

It collects per-fold/member records and summarizes supported
regression and directional metrics, such as R², correlation,
RMSE, MAE and directional accuracy. Missing metrics are not
treated as zero. Summary groups use training-window length
and member ID; the current aggregation does not separately
group by symbol and timeframe. Use independent orchestrations
or inspect the source per-run records when market-specific
comparison is required.

These summaries do not combine trade equity curves or establish
a statistically significant improvement.

## Simulator workloads

A model-free simulator run directory contains the recorded
`simulator.command.json`, `simulator.result.json`,
logs, `output/report.json` after a successful reporting run,
and `evaluation.json` when evaluated.

Comparison output:

```text
<artifact-root>/orchestrator/runs/<pipeline-id>/evaluation/comparison.json
```

This file lists collected evaluation records for the current
comparison; it is not an append-only experiment database.
Archive the exact comparison before rerunning a different market
matrix.

## What to retain

Record the source PISL and ORSL manifests, concrete configuration
files, suite and dependency versions, data identity and revision
where supported, artifact fingerprints, original result files and
logs. An output path alone is insufficient to reproduce the run.

Do not publish private model artifacts or research outputs when
sharing a successful public-tool example.
