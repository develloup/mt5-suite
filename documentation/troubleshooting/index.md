# Troubleshooting

This guide covers problems encountered while using the v1.1.0 applications and developing your own compatible EAs, indicators, research definitions, models and workflows. It is not a guide to maintaining or releasing the Suite itself.

## Find the failing layer

| Observable symptom | Start here |
| --- | --- |
| Application is not found, wrong version, Python import or GUI startup error | [Installation and runtime](installation.md) |
| Instrument list, raw coverage, conversion, store or calendar problem | [Market data](data-simulation.md) |
| Backtest fails, runs without trades, or yields unexpected results | [Simulation](simulation.md) |
| Own EA or indicator cannot load, initialize or calculate | [Native user programs](native-programs.md) |
| Query fails or returns unexpectedly few events | [Research](research-ml.md) |
| Feature, label, dataset, training or prediction problem | [Machine learning](machine-learning.md) |
| Native model library, artifact or prediction mismatch | [Inference](inference.md) |
| PISL/ORSL validation, stage cache, child process or run resume | [Automation](automation.md) |
| Reproducible problem remains | [Reporting issues](reporting.md) |

## A five-step diagnostic routine

1. **Identify** the actual Suite release, executable, user root and Python environment. A command in PATH may belong to another installation.
2. **Preserve** the first failing command or GUI profile, inputs and outputs. Do not retry into the same result directory if that would replace evidence.
3. **Isolate** the earliest failed boundary. Confirm the native archive before the converted store, the store before the simulation, and the model artifact before prediction.
4. **Reduce** to one instrument, one period, one model or one pipeline member. Keep data and runtime identity unchanged unless testing that specific factor.
5. **Verify** the result at that boundary, then repeat the original workload. Use a new output directory and compare effective settings.

## Choose a diagnostic that answers the question

| Check | What it establishes | What it does not establish |
| --- | --- | --- |
| `--version` (managed launcher) | Distribution identity | Working datasets or models |
| `--marketforge-paths` | Managed workspace resolution | Complete contents of the workspace |
| Python doctor / `python -m pip check` | Environment diagnostics or dependency declarations | Every optional backend can run |
| `mt5-convert status` | Registered prepared series and coverage | All requested provider data downloaded |
| `mt5-convert verify` | Catalog and referenced storage consistency | Correct calendar or complete strategy history |
| `mt5sim-cpp ea check` | Compatibility/loading check of the selected EA | Correct trading logic |
| `mt5-research query validate` | Valid query definition | Availability of market data or matching events |
| `mt5-model-check` | Model package checks | Native prediction parity |
| `mt5-inference-cli --library FILE --info` | Native library identity/load | Model weights or feature correctness |
| PISL / ORSL validation | Source and applicable loader checks | Successful execution of each stage |
| Pipeline / orchestration dry-run | Resolved plan | Runtime results |

See the [command reference](../reference/cli.md) for precise syntax and [user development testing](../development/testing.md) for writing tests for your own applications.

## Before changing anything

Do not delete the MarketStore, edit its SQLite catalog manually, install arbitrary dependency versions into a managed environment, bypass binary compatibility checks, strip preprocessing state from an artifact or clear every cache as a first response. These actions can hide the original cause and make a previously reproducible run impossible.

Commands in this chapter use Bash unless marked as platform-independent or Windows cmd.exe. Open the selected release's MarketForge Terminal, substitute your actual paths, and use only read/validation operations until you know which input needs repair.
