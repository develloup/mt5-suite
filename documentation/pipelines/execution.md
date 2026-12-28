# Executing pipelines

`mt5-run-pipeline` executes one concrete YAML definition. Compile
PISL first; do not pass a PISL source or modelset manifest directly
to the runner.

## Command-line reference

```bash
mt5-run-pipeline --help
mt5-run-pipeline generated/sample.yaml --project-root "$PWD" --dry-run
mt5-run-pipeline generated/sample.yaml --project-root "$PWD"
```

| Parameter | Effect |
| --- | --- |
| `definition` | Concrete YAML file |
| `--project-root PATH` | Override the definition's project root |
| `--dry-run` | Load definition, compile plan, resolve cache policy and print order; do not execute stages |
| `--rebuild STAGE` | Bypass the named stage's cache hit in this run; repeatable |
| `--rebuild-from STAGE` | Bypass hits from that stage onward in the current execution order |
| `--no-cache` | Bypass all existing cache hits for this run; does not delete the cache |

The rebuild arguments refer to stage IDs, not stage types or
artifact keys. They are checked against the plan.

## Project root resolution

Resolution uses, in order:

1. Explicit CLI project root.
2. The YAML definition's `project_root`.
3. The directory containing the definition.

Relative configured roots are interpreted relative to the definition's
directory. Use an absolute root (for example `"$PWD"`) to avoid
ambiguity when generated files are in a subdirectory. Stage-specific
paths and cache storage are resolved using the resulting project.

A practical layout:

```text
experiment/
  sources/
    demo.pisl
  generated/
    sample.yaml
    dsl-manifest.json
  data/
    candles/
  artifacts/
    models/
  .pipeline-cache/
```

MarketStore can reside outside this tree. Resolve its location
explicitly and keep private data out of public release directories.

## Understand execution output

The runner reports the pipeline ID, ordered stage IDs and resolved project.
After execution it reports each stage's status and produced artifacts,
including cache status when available. It can print evaluation summaries
when the execution context contains compatible evaluation artifacts.

| Result | Meaning |
| --- | --- |
| `dry_run=true` | Plan validated without running the workload |
| `cache=stored` | Cacheable output persisted |
| `cache=hit` | Reused compatible persisted result |
| `status=completed` | Execution completed |
| `[ERROR]` | An exception prevented the requested operation |
| `[CANCELLED]` | Keyboard interruption |

Successful completion returns zero, exceptions return one and
keyboard interruption returns 130. Ordinary argument parsing errors
are reported by the CLI parser.

## Execute incrementally

Start with a short preparation-only definition. Verify the input
and feature configuration, then add stages for split, training or
inference and evaluation. Record the configuration before running
long jobs.

The runner does not offer a generic arbitrary stage selection
or distributed stage scheduler. Rebuild switches control cache reuse
within the compiled plan, rather than skipping unrelated operations.
For coordinating several concrete runs, see
[Orchestration](../orchestration/index.md).

## Reproducible runs

Use the same release, source manifest, data revision and context.
Preserve artifacts and results with each experiment. Prefer explicit
backend selection and seeds where available. A cache hit is evidence
of matching cache identity, not proof that every external factor is
identical.
