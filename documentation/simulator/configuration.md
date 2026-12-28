# Simulator configuration

<!-- release-review-required -->

> **Draft:** Review against the latest published stable release before publication.

The simulator supports three different kinds of settings. Keep them separate:

| File or mechanism | Scope |
| --- | --- |
| Simulator TOML | Paths, market provider mappings, broker calendar, simulation/account/execution defaults and symbol specifications. |
| GUI INI test profile | GUI test setup, environment, input values and ranges. |
| EA/Indicator SET preset | Program input values and optional optimization metadata. |
| CLI arguments | Explicit overrides for the current CLI invocation. |

The managed MarketForge installation loads `Config/config.toml` under its
user root unless `--config` selects another file. Standalone native runs
default to `~/.mtsim/config.toml`. An absent default file is allowed; an
explicitly selected missing file is an error.

Explicit CLI options override the corresponding TOML values. GUI startup
uses configuration defaults, persisted preferences and supplied overrides;
always inspect the Environment and Settings before running.

## A minimal reproducible profile

Create a separate TOML file, replacing the absolute project path with your
actual root. This is an independently authored example using synthetic
account settings, not a broker profile.

```toml
[paths]
project_root = "/absolute/path/to/your/workspace"
output_dir = "Output"
log_dir = "Logs"

[market_data]
store_dir = "MarketData"

[market_data.providers]
EURUSD = "dukascopy"

[calendar]
mode = "utc"

[simulation]
balance = 10000.0
currency = "EUR"
leverage = 100.0
lot_size = 0.10
slippage = 0.0
commission_per_lot = 0.0
mql_tester = 1
stop_timeout_seconds = 30

[execution_stress]
quote_delay_ms = 0
quote_delay_jitter_ms = 0
seed = 1

[account]
margin_mode = "hedging"
stopout_mode = "percent"
margin_so_call = 50.0
margin_so_so = 30.0
fifo_close = false
hedge_allowed = true
trade_allowed = true
limit_orders = 0
limit_positions = 0
```

Absolute paths are accepted; relative store, output, log and boundary
paths are resolved against the project root. Program and explicit
library search paths are resolved relative to the invoking process's
working directory. Use actual absolute paths, not shell variables expecting
TOML to expand them. On Windows prefer forward slashes or correctly escaped
backslashes in quoted TOML strings.

Use `mt5sim-cpp run --config /path/to/profile.toml` plus EA, symbol,
timeframe and dates, or initialize the GUI with
`mt5sim-gui --config /path/to/profile.toml`. The actual run loads the TOML;
the stub config subcommands do not manage the file.

## Provider resolution

Source selection is per symbol. A store can include different providers for
different instruments. For example, a local profile could contain:

```toml
[market_data.providers]
EURUSD = "dukascopy"
USDJPY = "mt5"
```

These are illustrative mappings, not claims that both data sources are
installed. The provider and native symbols must exist in the user's store.
An EA that requests additional instruments needs those datasets too.
CLI `--market-data-provider` selects the primary symbol's source and
`--symbol-provider` overrides named mappings. The two must agree when
both specify the primary symbol.

When several sources exist for one symbol and no unambiguous resolution
is available, select one explicitly. The GUI symbol chooser retains the
selected provider/native dataset identity; for secondary symbols use the
configured provider mappings. Never combine observations from two
providers within one instrument series.

## Choose the calendar

| Mode | Required settings |
| --- | --- |
| utc | `mode = "utc"`; no alternate clock parameters. |
| timezone | `mode = "timezone"` and IANA `broker_timezone`. |
| fixed-offset | `mode = "fixed-offset"` and `broker_offset_minutes`. |
| mt5-boundaries | `mode = "mt5-boundaries"`, `boundary_dir`, exactly one timezone or fixed offset, optional `boundary_extension`. |

For a timezone profile, replace the entire calendar section with, for example:

```toml
[calendar]
mode = "timezone"
broker_timezone = "Europe/Helsinki"
```

This is an example of a DST-aware zone, not a universal broker timezone.
For a fixed clock replace it with:

```toml
[calendar]
mode = "fixed-offset"
broker_offset_minutes = 120
```

For exported bar-opening timestamps:

```toml
[calendar]
mode = "mt5-boundaries"
boundary_dir = "BarBoundaries"
boundary_extension = ".parquet"
broker_timezone = "Europe/Helsinki"
```

The boundary files control the candle calendar; the separately configured
server clock controls server-visible times and test date range interpretation.
CLI calendar overrides are grouped: when supplying a calendar parameter,
include `--calendar-mode` with all required parameters for the selected mode.
An explicit mode selects a fresh calendar configuration rather than inheriting
other calendar options from TOML. Remove incompatible old parameters when
switching file-based modes. Preserve
UTC storage; do not shift stored timestamps to imitate broker time.

## Symbol and account specifications

The `[account]` section controls simulated margin mode (hedging, netting or
exchange), stop-out units (percent or money), margin thresholds, FIFO and
hedging/trading permission flags and account order/position limits.
A zero order/position limit means unlimited.

Use `[symbols.SYMBOL]` sections for broker-dependent symbol properties.
The supported fields include:

| Category | Keys |
| --- | --- |
| Classification and calculation | group, trade_calc_mode, currency_base, currency_profit, currency_margin |
| Price and contract | digits, point, tick_size, tick_value, contract_size |
| Volume constraints | volume_min, volume_max, volume_step, volume_limit |
| Execution policy | filling_mode, order_mode, trade_mode, trade_execution, stops_level, freeze_level |
| Margin | initial_margin, maintenance_margin, margin_hedged |
| Swap metadata | swap_mode, swap_rollover3days, swap_long, swap_short |

A configured symbol uses those fields with runtime defaults for missing
properties. Synthetic fallback specifications are not broker-specific
contracts. Copy or derive accurate properties for the intended instrument
from your authorized broker metadata, including the correct lot scale;
do not re-use forex settings for metals or index contracts without validation.
The presence of a symbol metadata field is not proof of every fee or
execution behavior being simulated exactly.

Keep these properties in the reproducibility record. The chart symbol and
native provider identity alone do not tell you margin, commission, contract
size or position accounting rules.
