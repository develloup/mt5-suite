# Command-line reference

The managed v1.1.0 distribution includes native tools and 44 Python console entry points from the five Python tool packages. The [toolbox](../getting-started/toolbox.md) maps those entry points to packages. This chapter groups commands by user task and preserves parser syntax, including the actual names of subcommands.

| Task | Reference | Python entry points |
| --- | --- | ---: |
| Acquire/check/convert market data | [Data commands](cli-data.md) | 20 |
| Research and query execution | [Research commands](cli-research.md) | 1 |
| Feature engineering, training and prediction | [Machine learning commands](cli-ml.md) | 14 |
| Pipeline and orchestration execution | [Automation commands](cli-automation.md) | 9 |
| Simulate and manage the installed Python environment | [Native and managed commands](cli-native.md) | — |

## Reading a usage block

- Text without brackets is required; options in square brackets are optional.
- A value such as `--config CONFIG` requires a path or value after the option.
- Braces denote alternative choices. An ellipsis indicates additional or repeatable input according to that parser.
- Use `COMMAND --help` or `COMMAND SUBCOMMAND --help` to see argument descriptions, defaults and aliases. Defaults are command-specific; do not assume a switch working for one entry point exists on another.
- A managed launcher may implement `--version` or workspace diagnostics separately from the underlying Python parser.

## Common checks

Run commands in the [MarketForge Terminal](../getting-started/python-environment.md) for your active installation and Python profile:

```text
mt5sim-cpp --marketforge-paths
mt5-convert --help
mt5-convert status --help
mt5-research query validate --help
mt5-model-check --help
mt5-run-pipeline --help
mt5-orchestrate --help
```

An accepted argument list is not proof that the input files, model dependency, calendar, account or data coverage are valid. Check execution status and command-specific outputs, not just the presence of a result directory. Exit-code conventions are defined by the individual tools; a successful help invocation does not validate a workflow.

Paths with spaces need normal shell quoting. The syntax blocks are platform-independent argument lists, not shell scripts; use the continuation syntax of Bash or Windows cmd.exe when constructing invocations.
