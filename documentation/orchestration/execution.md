# Running orchestrations

## CLI entry points

```bash
mt5-orchestrate --help
mt5-orchestrate demo --dry-run
mt5-orchestrate --config /path/to/orchestration.yaml --dry-run
```

Supply valid repository and artifact roots; the abbreviated commands
assume discovery has been configured. The full example appears
in [First orchestration](workflow.md).

### Configuration and market overrides

| Option | Effect |
| --- | --- |
| positional orchestration | Logical ID relative to the repository |
| `-c, --config PATH` | Explicit YAML configuration path |
| `--models-root PATH` | Model repository |
| `--orchestrations-root PATH` | Orchestration repository |
| `--model ID` | Override the selected model ID for a model workload |
| `--symbols SYMBOL …` | Override symbol list |
| `--timeframes TF …` | Override timeframe list |
| `--train PERIOD` | Override training periods; repeatable |
| `--validation PERIOD` | Override validation periods; repeatable |
| `--test PERIOD` | Override test periods; repeatable |
| `--forward PERIOD` | Forward periods or simulator-period override; repeatable |
| `--variant ID` | Variant IDs; repeatable |
| `--seed INT` | Run seed metadata; set trainer seeds in the model configuration |
| `--tag TAG` | Override run tags; repeatable |

CLI values override applicable YAML configuration and defaults.
Override lists are not necessarily appended to YAML lists.
For runtime roots see [Repositories and roots](repositories.md).

### Execution controls

| Option | Effect |
| --- | --- |
| `-j, --jobs N` | Maximum local parallel jobs |
| `--pipeline-command NAME` | Override pipeline executable |
| `--project-root PATH` | Project context |
| `--store-dir PATH` | MarketStore location for model stages |
| `--source ID` | MarketStore source for model stages |
| `--revision N` | Optional model MarketStore revision |
| `--ea-root PATH` | EA directory for bare artifact names |
| `--artifact-root PATH` | Runtime output root |
| `--run-id ID` | Explicit ID for one resolved context/run |
| `--timeout SECONDS` | Per-run timeout; zero means unlimited |
| `--max-runs N` | Safety limit on resolved workload size; zero unlimited |
| `--dry-run / --no-dry-run` | Plan only or execute |
| `--resume / --no-resume` | Reuse completed runs where supported |
| `--force / --no-force` | Override run reuse |
| `--fail-fast` | Stop processing after error where possible |
| `--keep-going` | Continue after failed runs |
| `--log-level` | DEBUG, INFO, WARNING, ERROR |

The YAML `run` section supports only seed, jobs, resume,
fail_fast, max_runs and timeout_seconds. Do not copy every CLI
option into that mapping. Defaults are one job, unlimited
timeout/expansion, no resume and no fail-fast.

Legacy walk-forward CLI options do not implement actual model
window generation. Use [experiment configuration](experiments.md).

## Dry run versus actual run

A dry run resolves definitions, creates run directories and writes
the resolved YAML, manifests or simulator commands. It does not
launch the child workload. It is not a no-write operation and
does not guarantee valid input files or a valid stage plan at runtime.

The model workload checks the expansion cap after preparing
its run files. Use this protection to prevent executing too many
workers' workloads, not to limit all planning disk activity.

## Resume and force

```bash
mt5-orchestrate demo --resume
mt5-orchestrate demo --resume --force
```

With otherwise identical roots and inputs, resume skips a model
run having a completion marker. Force prevents that skip.
The child pipeline may still use its own stage cache: forcing
an orchestrator run is not equivalent to `mt5-run-pipeline --no-cache`.

A simulator workload checks its persisted completion result and
report for reuse. The model-free simulator run ID includes the
EA binary fingerprint when available.

If relevant external data or binaries change, review run identity
before using resume. Never treat a completed marker as cryptographic
proof that every source file is unchanged.

## Parallel jobs and failure policy

The limit is the number of local child workloads executing in
parallel. With multiple jobs, fail-fast cancels pending work when
possible; already running workers can finish. It is not an
instantaneous cancellation of every process. Keep-going allows
independent runs to complete despite a failing member.

A model child timeout is recorded as a failed run. Inspect logs and
the terminal marker. Interrupting work can leave partial
outputs; do not deploy an incomplete modelset.

## Return status

The CLI returns zero when its reported execution succeeds, one
for execution failures or other runtime exceptions, and two for
handled configuration and repository discovery errors. Invalid
CLI usage normally returns two; keyboard interruption returns 130.
For fail-fast or interrupted batches, inspect individual results
rather than assuming every planned run was executed.

A successful process exit does not imply that every expected
evaluation was available. Review the aggregate status and member
recorded states described in [Run artifacts](results.md).
