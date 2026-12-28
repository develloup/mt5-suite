# Native and managed commands

## Simulator

```text
mt5sim-cpp --help
mt5sim-cpp run --help
mt5sim-cpp ea --help
mt5sim-cpp config --help
mt5sim-cpp --marketforge-paths
```

| Invocation | Purpose |
| --- | --- |
| `mt5sim-cpp run` | Execute a backtest; supply `--ea`, `--start` and `--end`. |
| `mt5sim-cpp ea info FILE` | Inspect a compatible module and its declared inputs. |
| `mt5sim-cpp ea check FILE` | Check loading and compatibility. |
| `mt5sim-cpp config path` | Identify the active configuration path in the managed runtime. |
| `mt5sim-cpp --marketforge-paths` | Inspect the managed runtime and workspace paths. |
| `mt5sim-gui` | Open the graphical simulator. |

The full native option table, defaults and examples are in the [simulator CLI reference](../simulator/cli.md). In particular, `--start` and `--end` use DD.MM.YYYY calendar dates, `--ea-config KEY=VALUE` overrides SET values, and `--symbol-provider SYMBOL=SOURCE` is an explicit per-symbol mapping. The managed config path operation is distinct from standalone native config commands. The GUI has its own [profile and configuration conventions](../simulator/configuration.md).

## Native inference CLI

```text
mt5-inference-cli --library FILE --info
mt5-inference-cli --library FILE --model DIR --features 0.1,0.2,0.3
```

The first invocation inspects the actual backend library and inference ABI.
The second is an example for an artifact expecting three features; supply the
compatible artifact, actual input count and ordered feature vector.
The CLI does not generate features from historical data or execute trades.
See [First native prediction](../inference/quick-start.md), [artifact contract](../inference/artifacts.md)
and [diagnosing native inference](../troubleshooting/inference.md).

## Managed Python environment

| User command (Linux) | Purpose |
| --- | --- |
| `marketforge-python-setup --profile base` | Prepare all five tools with mandatory dependencies. |
| `marketforge-python-setup --profile full` | Prepare the full dependency profile. |
| `marketforge-python-doctor` | Inspect the managed Python environment. |

On Windows, use the installed setup and Terminal entry points described in [Managed Python environment](../getting-started/python-environment.md). Use Python 3.12 for the handbook examples and verify the actual interpreter selected by managed setup; supported versions and backend availability depend on the published dependency inventory and platform. Do not confuse these environment commands with the 44 Python application entry points.

## Libraries rather than executables

The C++ SDK, EA and indicator modules and the native inference libraries provide callable interfaces rather than separate end-user CLI programs. See the [SDK API](../sdk/api.md), [native inference API](../inference/api.md), [backend selection](../inference/backends.md) and [development guide](../development/native.md).
