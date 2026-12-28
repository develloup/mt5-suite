# Command-line interface

<!-- release-review-required -->

> **Draft:** Review against the latest published stable release before publication.

Use `mt5sim-cpp` for a repeatable, unattended EA simulation. It consumes
the existing MarketStore directly. It does not download market data or
compile a program during a run.

## Discover commands

```bash
mt5sim-cpp --help
mt5sim-cpp run --help
mt5sim-cpp ea --help
mt5sim-cpp config --help
mt5sim-cpp --marketforge-paths
```

| Command | Purpose |
| --- | --- |
| `run` | Run one native Expert Advisor over a historical interval. |
| `ea info FILE` | Inspect a compatible EA's declared metadata and inputs. |
| `ea check FILE` | Check loading/compatibility of an EA. |
| `config path` | Print the managed simulator config path; see standalone caveat below. |
| `--marketforge-paths` | Print managed installation/workspace paths. |

The registered `config show/get/set/unset/validate` commands are stubs in
this release: they print a diagnostic instead of performing the advertised
configuration operation. Do not rely on their exit status as confirmation
that TOML was loaded, edited or validated. In standalone mode `config path`
also prints a legacy path rather than the actual TOML default. Edit TOML
explicitly and use `run --config FILE` to select it.

## Run a first backtest

Set `EA` to the matching installed DemoEA library as in
[Run your first backtest](../getting-started/quick-start-backtest.md).
Use a distinct output directory for each run.

```bash
mt5sim-cpp ea info "$EA" --root-dir "$MT5_ROOT"
mt5sim-cpp ea check "$EA" --root-dir "$MT5_ROOT"

mt5sim-cpp run --root-dir "$MT5_ROOT" \
  --market-data-dir "$MT5_STORE" --market-data-provider dukascopy \
  --ea "$EA" --symbol EURUSD --timeframe M5 \
  --start 02.07.2025 --end 02.07.2025 --calendar-mode utc \
  --output-dir "$MT5_OUTPUT_ROOT/Backtests/cli-example" \
  --run-id cli-example
```

```bat
mt5sim-cpp run --root-dir "%MT5_ROOT%" ^
  --market-data-dir "%MT5_STORE%" --market-data-provider dukascopy ^
  --ea "%EA%" --symbol EURUSD --timeframe M5 ^
  --start 02.07.2025 --end 02.07.2025 --calendar-mode utc ^
  --output-dir "%MT5_OUTPUT_ROOT%\Backtests\cli-example" ^
  --run-id cli-example
```

Only EA, start and end are required parser options; an effective root and
valid data directory are also necessary. Prefer explicit symbols,
timeframes and output paths rather than depending on defaults.

## Run options

### Program and input settings

| Option | Meaning |
| --- | --- |
| `--config FILE` | Explicit simulator TOML. |
| `--ea FILE` | Required matching native EA module. |
| `--ea-set FILE` | MT5-style SET preset values. |
| `--ea-config KEY=VALUE` | Repeatable program input override, taking precedence over the SET value. |
| `--library-path DIR` | Repeatable declared native dependency directory, relative to current working directory. |

Use quoted input arguments for values with whitespace. Input names must
match the module; duplicate explicit input keys are rejected. An unknown
SET name normally produces a warning and is skipped; an unknown explicit
override remains an error. The SET optimization ranges are not executed
by the CLI.

### Market data and period

| Option | Meaning |
| --- | --- |
| `--symbol SYMBOL` | Primary symbol (default EURUSD). |
| `--timeframe TF` | Supported timeframe code (default M15). |
| `--start DD.MM.YYYY` | Required inclusive first calendar date. |
| `--end DD.MM.YYYY` | Required inclusive last calendar date. |
| `--root-dir DIR` | Project root. |
| `--market-data-dir DIR` | Indexed MarketStore directory. |
| `--market-data-provider SOURCE` | Primary symbol's provider. |
| `--symbol-provider SYMBOL=SOURCE` | Repeatable explicit source mapping for a symbol. |

The root and data directory must exist. Without an explicit store path,
the configured store or project-relative MarketData is used. A unique
provider can be selected automatically where no override is needed.
Conflicting explicit source overrides are errors; data from another source
is not substituted silently.

### Calendar

| Option | Meaning |
| --- | --- |
| `--calendar-mode MODE` | utc, timezone, fixed-offset, mt5-boundaries. |
| `--broker-timezone ZONE` | IANA timezone for the server clock. |
| `--broker-offset-minutes N` | Fixed UTC offset in minutes. |
| `--boundary-dir DIR` | Exported MT5 bar-boundary directory. |
| `--boundary-extension EXT` | Boundary file extension (default .parquet). |

When supplying any calendar parameter on the command line, specify
`--calendar-mode` as well, including all required mode parameters.
Timezone and fixed-offset options must be consistent with the chosen
calendar. Boundary mode requires the boundary directory and exactly one
server clock specification. See [Simulator configuration](configuration.md).

### Account and execution

| Option | Meaning |
| --- | --- |
| `--balance N` | Initial balance (fallback 10000). |
| `--currency CODE` | Account currency (fallback EUR). |
| `--leverage N` | Positive leverage ratio (fallback 100). |
| `--lot-size N` | Default positive lot size (fallback 0.10); EA order volume may differ. |
| `--slippage N` | Absolute price slippage, not a count of points. |
| `--commission-per-lot N` | Commission per lot. |
| `--stress-quote-delay-ms N` | Fixed historical quote delay in milliseconds. |
| `--stress-quote-delay-jitter-ms N` | Additional deterministic jitter from 0 to N milliseconds. |
| `--stress-seed N` | Deterministic stress seed (fallback 1). |

Account defaults can be overridden by configuration. A delay is simulated
against historical quotes, not real network latency. See
[Account and trading model](trading.md).

### Runtime context

| Option | Meaning |
| --- | --- |
| `--mql-tester 0/1` | Terminal-like simulation or tester context; default 1. |
| `--mql-optimization 0/1` | Mark this run as an optimization pass. |
| `--mql-forward 0/1` | Mark this run as a forward pass. |
| `--optimization-pass N` | Numeric pass ID used by supported frame APIs. |

Optimization/forward flags require tester mode; a nonzero pass ID requires
optimization mode. These flags set context, not a scheduler. The CLI still
runs one EA, one interval and one input configuration.

### Results and logging

| Option | Meaning |
| --- | --- |
| `--output-dir DIR` | Destination for inputs.json and report.json. |
| `--log-dir DIR` | Optional simulator log file directory. |
| `--run-id ID` | External run identifier for correlating results. |

Output and log directories can be created as needed. An explicitly empty
path does not disable CLI logging; omission retains configured behavior.

## Check result and return status

A successful run exits zero and writes a completed report. Nonzero exit
means investigate the error; some early failures cannot create a report.
Read the matching result and inputs:

```bash
python -m json.tool "$MT5_OUTPUT_ROOT/Backtests/cli-example/inputs.json"
python -m json.tool "$MT5_OUTPUT_ROOT/Backtests/cli-example/report.json"
```

Do not reuse an old output directory to infer the status of a new failed run.
See [Results and compatibility](results.md).
