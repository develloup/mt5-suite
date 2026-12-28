# Environment and path reference

## Managed workspace paths

These variables are set for the MarketForge Terminal and inherited by its child processes. They are not global system settings.

| Variable | Managed value |
| --- | --- |
| `MARKETFORGE_HOME` | Absolute managed root |
| `MT5_ROOT` | Workspace root |
| `MT5_STORE` | `<root>/MarketData` |
| `MT5_MODELS_ROOT` | `<root>/Models` |
| `MT5_ORCHESTRATIONS_ROOT` | `<root>/Orchestrations` |
| `MT5_LOGS_ROOT` | `<root>/Logs` |
| `MT5_REPORTS_ROOT` | `<root>/Reports` |
| `MT5_OUTPUT_ROOT` | `<root>/Output` |
| `MT5_BENCHMARK_ROOT` | `<root>/Benchmark` |

Default roots: Linux `~/.marketforge`; Windows `%LOCALAPPDATA%/MarketForge` or the selected installer data root. A different `MARKETFORGE_HOME` selects a different managed workspace, not a migration. See [workspace setup](../getting-started/workspace.md) for platform-specific commands and the complete directory layout.

## Tool-specific root settings

| Setting | Consumer / role |
| --- | --- |
| `MT5_PROJECT_ROOT` | Orchestration project discovery fallback for `--project-root` |
| `MT5_ARTIFACT_ROOT` | Orchestration artifact discovery fallback for `--artifact-root` |
| `MT5_STORE_DIR` | Orchestration explicit environment fallback before `MT5_STORE` |
| `SEC_USER_AGENT` | SEC access identity where supported |
| `SEC_DIR` | SEC cache/input root where supported |

These are not all set by the managed Terminal. In particular, `--store`, `--store-dir`, `--market-data-dir` and `--root-dir` do not share one universal parser. Verify the options in the relevant [CLI reference](cli.md).

## Resolution and precedence

- Managed runtime: use `mt5sim-cpp --marketforge-paths` to inspect effective paths; explicit managed root selection can override the standard location.
- Orchestration discovery: explicit CLI roots, applicable environment variables, then managed or documented workspace discovery; the detailed order is in [repositories and runtime roots](../orchestration/repositories.md).
- Simulator: an explicit `--config FILE` selects TOML, and supported command options override applicable TOML settings. Relative paths have different bases depending on the setting; see [simulator configuration](../simulator/configuration.md).
- Program input: an explicit EA input override takes precedence over the same SET value. An EA's internal declared defaults remain relevant for inputs that are not set.

Do not rely on an environment variable that a particular command does not read. Inspect the resolved destination before running conversion, maintenance or workflows that create files.

## Reproduce the environment

Record the release, platform, active Python profile, backend and version compatibility, root paths and resolved input files. Keep the release-specific Python environment separate from development environments. Python 3.12 is the recommended interpreter for the examples; the published supported-version/profile inventory determines other compatible environments. Optional dependencies are profile- and platform-dependent.

```text
mt5sim-cpp --marketforge-paths
mt5-convert --version
mt5-research --version
mt5-model-check --version
```

These version invocations are for the managed launchers. See [Python environment](../getting-started/python-environment.md) for setup and diagnostics.
