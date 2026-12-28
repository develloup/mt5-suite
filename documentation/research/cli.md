# Research CLI

<!-- release-review-required -->

> **Draft:** Review against the latest published stable release before publication.

The `mt5-research` executable is the command-line entry point of the
research component. Use the installed Python 3.12 environment for
v1.1.0. No graphical editor or database server is required.

```bash
mt5-research --help
mt5-research query --help
mt5-research query run --help
mt5-research study --help
```

## Declarative queries

| Subcommand | Required inputs | Optional inputs |
| --- | --- | --- |
| `query validate` | `--file` | `--output` |
| `query explain` | `--file` | `--output` |
| `query capabilities` | None | `--output` |
| `query run` | `--file`, `--store-dir` unless managed store configured | `--source`, `--revision`, `--output` |
| `query discover` | `--file`, `--store-dir` unless managed store configured | `--source`, `--revision`, `--output` |
| `query compare` | `--file` or both `--left` and `--right` | `--output` |

`--file` accepts MRQL or the corresponding JSON-v2 SELECT definition
for validate, explain and run. Discovery accepts a plan in native
MRQL or JSON. Comparison reads saved result JSON files, optionally
through a separate COMPARE statement. Neither is a SELECT definition.

All these commands emit JSON; `--output` additionally writes the
JSON to a file (create the parent directory first). Validation,
explanation and capabilities do not require market data. Running
and discovery use the MarketStore provider.

## Classic research and analysis

| Subcommand | Inputs and options |
| --- | --- |
| `demo` | `--output DIR` |
| `run` | `--query FILE --output DIR`, plus candle file(s) or MarketStore inputs; optional `--tick-file`, `--sec-root`, `--timeframe` |
| `study` | `--study FILE --output DIR`, MarketStore inputs, optional `--timeframe`, `--sec-root`, `--continue-on-error`, `-j/--jobs` |
| `summarize-study` | `--input DIR` |
| `analyze-segments` | `--input DIR --horizon DURATION`, optional `--min-samples` |
| `validate-segments` | `--input DIR --horizon DURATION`, optional `--min-samples` |
| `analyze-execution` | `--input DIR --horizon DURATION`, optional `--cost-bp` and `--top` |
| `compare-direction-retracement` | `--input DIR --horizon DURATION`, optional `--cost-bp` |
| `audit-ml-labels` | `--dataset-dir DIR --signals FILE --output DIR`; optional comparison store and audit settings |
| `sec-status` | `--sec-root DIR --identifier ID` |

Classic `run` can use repeatable `--candle-file FILE` or a store
(`--store-dir DIR --source ID [--revision N]`).
Use one candle input method per experiment. Optional tick files
are repeatable. A study always uses a store and requires the source.
Classic outputs are directories, not individual result JSON files.

## Operational checks

- If the command is missing, verify the Python environment and installed
  components before changing any query.
- If parsing succeeds but execution fails, compare objects and events
  against `query capabilities`; the language catalog and runtime are
  not identical.
- A zero event count can be a valid result. Check source, instrument,
  revision, timeframe and boundaries first.
- Store and result paths may be relative to the working directory.
  Paths inside a discovery plan, comparison statement or study
  template reference resolve relative to the containing file.
- Treat nonzero process exit status as failure. The query execution CLI
  reports validation or execution errors; do not infer success solely
  from an old output file.

See the individual chapters for the expected input and result contracts.
