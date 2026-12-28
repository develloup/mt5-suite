# Graphical user interface

<!-- release-review-required -->

> **Draft:** Review against the latest published stable release before publication.

Launch **MarketForge Simulator** from the installed desktop application menu,
or launch the native binary from MarketForge Terminal.

```bash
mt5sim-gui --root-dir "$MT5_ROOT" --market-data-dir "$MT5_STORE"
```

```bat
mt5sim-gui --root-dir "%MT5_ROOT%" --market-data-dir "%MT5_STORE%"
```

The GUI opens interactively; launching it with test settings does not start
an unattended run. It is not necessary to start a separate CLI process.

## Workspace

| Area | Purpose |
| --- | --- |
| Market Watch | Find instruments and their historical tick coverage; open and replay charts. |
| Experts | Search native EA and indicator modules. The navigator has EAs and Indicators tabs. |
| Main chart | Historical price series, active program plots, chart objects and available trade markers. |
| Strategy Tester | Configure, execute and analyse bounded simulations. |
| Environment | Shared market-data, directory and calendar settings. |
| Tester toolbar | Start, pause, step, stop, visual mode and speed controls. |
| Chart tools | Insert and manipulate supported graphical chart objects. |

Show or hide the principal dock panels through **View**. The Environment
and Strategy Tester panels are separate; an account deposit is not an
Environment directory setting. The Journal and Simulator result/log tabs
are in Strategy Tester.

## Choose your environment

Open **View → Environment**. Check these values first:

| Field | What to select |
| --- | --- |
| Root directory | Your local project/data workspace, not the binary directory by default. |
| Market Data Store | Existing indexed MarketStore root. |
| Output directory | Destination for machine-readable run artifacts. |
| Log directory | Optional file logging destination; an empty GUI value disables file logging. |
| Experts directory | Directory containing matching native EAs. |
| Indicators directory | Directory containing matching native indicators. |
| Libraries directory | Directory containing declared native dependencies. |
| Calendar mode | UTC, timezone, fixed-offset or exported MT5 boundaries. |
| Broker timezone / offset | Server clock used where required by calendar mode. |
| MT5 boundary directory / extension | Actual exported bar boundaries for boundary mode. |

The initial values depend on installation, default TOML, stored preferences
and explicit startup arguments. Review the resolved values rather than
assuming the defaults of a different machine. Changing directory settings
can change which modules and datasets are available. See
[Simulator configuration](configuration.md).

## Find and open a program

1. Show **View → Experts** and choose the EAs tab.
2. Filter the list by program name. A double-click selects the EA in
   Strategy Tester, rather than trading a live chart.
3. For an indicator, use the Indicators tab and drag the desired native
   module onto a chart or subwindow, or choose Indicator in Strategy Tester.
4. Instead of the navigator, use the program browse control in Tester
   Settings to select a compatible module explicitly.

If an expected module is absent, check the directory, platform extension
and compatibility. A copied binary from an unrelated SDK release may not load.

## Start a single test

1. Open **View → Strategy Tester**. In Overview choose **Single test**.
2. In Settings choose program, symbol, timeframe and broker-date interval.
3. Set Forward to No for the initial test. Review Deposit, Currency,
   Leverage, Delay and Visual mode.
4. In Inputs inspect the EA's current values; load a SET preset if needed.
5. Press **Start**. Inspect the progress, Journal and Simulator tabs.
6. On completion open Backtest for the report and trade results.

See [Strategy Tester](strategy-tester.md) for other modes and replay controls.
For choosing a symbol to view without a bounded tester run, use
[Market Watch](market-watch.md).

## Save profiles and recover previous settings

**File → Save test profile…** writes an INI profile of the GUI's settings.
Use **File → Open test profile…** to restore it. Test history in Overview
records individual started attempts and their status. Double-click a test
history entry to restore its settings, then review it before starting again.
An INI file is different from the simulator configuration TOML and from
an EA-specific SET file.

The GUI also remembers many preferences such as selected directories,
timeframe and Market Watch replay date. Preferences and the test history
are not a complete archive of the market data or compiled program.

## Startup arguments

The GUI has its own argument parser. Use `mt5sim-gui --help`; do not simply
copy every CLI `run` flag into the GUI command. It accepts explicit program,
SET and EA input overrides, symbol/timeframe, dates, balance/currency,
root/store/output/log paths, calendar options and `--config`. The GUI does
not accept the CLI's `run` subcommand, `--library-path` or
`--symbol-provider` options; configure the corresponding library directory
or source mappings through the supported GUI/TOML interfaces. The primary
source is selected in the tester symbol chooser; mappings for secondary
symbols can be supplied in TOML.

For example, after locating the DemoEA as described in Getting Started:

```bash
mt5sim-gui --ea "$EA" --root-dir "$MT5_ROOT" \
  --market-data-dir "$MT5_STORE" --symbol EURUSD --timeframe M5 \
  --start 02.07.2025 --end 02.07.2025 --calendar-mode utc
```

Review the settings and click Start. This command initializes the GUI;
it is not a scriptable replacement for `mt5sim-cpp run`.

The remaining chapter describes controls by their labels in the supplied
v1.1.0 sources. Some result and indicator labels are German; desktop style
and panel arrangement can vary by platform.
