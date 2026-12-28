# Run your first backtest

<!-- release-review-required -->

> **Draft:** Review against the latest published stable release before publication.

Use the prepared EURUSD data from the preceding example. This is a local
simulation using the bundled `DemoEA`, which is intended for demonstration
and diagnosis. It can place simulated orders. Do not use it as a live
trading strategy or as evidence of future returns.

## 1. Locate and check the EA

From MarketForge Terminal:

```text
mt5sim-cpp --marketforge-paths
```

Locate `demo_ea.so` on Linux or `demo_ea.dll` on Windows. The diagnostic
lists the user `experts` directory and `bundled_experts` directory. Bundled
modules reside with the installation or examples selected by the installer;
user modules are kept separately.

For the default Linux installation, the bundled file is expected at
`/usr/lib/marketforge/bin/eas/demo_ea.so`. On Windows with the example
Expert Advisors installed, look in `%MT5_ROOT%\Experts\demo_ea.dll`.
Always verify the actual path and choose the EA matching the running
Suite's SDK/ABI. Do not copy a binary from a different release.

Check the selected module first.

Linux/Bash:

```bash
EA="/usr/lib/marketforge/bin/eas/demo_ea.so"
mt5sim-cpp ea check "$EA" --root-dir "$MT5_ROOT"
```

Windows/cmd.exe:

```bat
set "EA=%MT5_ROOT%\Experts\demo_ea.dll"
mt5sim-cpp ea check "%EA%" --root-dir "%MT5_ROOT%"
```

Replace the example path if the actual module is located elsewhere.
If missing, install the matching released example module or create a
minimal EA with the SDK rather than using an unrelated DLL.

## 2. Run an explicit UTC simulation

Choose a previously unused report directory for the example. If repeating the
run, change the output directory so you can compare results.

Linux/Bash:

```bash
mt5sim-cpp run \
  --root-dir "$MT5_ROOT" \
  --market-data-dir "$MT5_STORE" \
  --market-data-provider dukascopy \
  --ea "$EA" \
  --symbol EURUSD --timeframe M5 \
  --calendar-mode utc \
  --start 02.07.2025 --end 02.07.2025 \
  --output-dir "$MT5_OUTPUT_ROOT/Backtests/first-backtest"
```

Windows/cmd.exe:

```bat
mt5sim-cpp run ^
  --root-dir "%MT5_ROOT%" ^
  --market-data-dir "%MT5_STORE%" ^
  --market-data-provider dukascopy ^
  --ea "%EA%" ^
  --symbol EURUSD --timeframe M5 ^
  --calendar-mode utc ^
  --start 02.07.2025 --end 02.07.2025 ^
  --output-dir "%MT5_OUTPUT_ROOT%\Backtests\first-backtest"
```

The simulator uses DD.MM.YYYY dates and an inclusive end date. For this
example, using the same start and end date selects one calendar day, with
UTC boundaries specified explicitly. The source selection avoids ambiguity
when the store contains multiple providers.

The demo EA is designed around EURUSD; selecting a different symbol without
reviewing the EA is not an equivalent test. EAs that require more history,
additional symbols or indicators may need a larger data preparation range.

## 3. Inspect the result

Review the CLI output and the generated `inputs.json` and `report.json` in the specified
output directory. On successful completion the report records a completed
status and contains simulation metrics. Examine the actual market data range,
replayed observations, account conditions and trade/report evidence before
interpreting the outcome. A zero-trade result alone need not indicate a
failure for a different EA; review its logic and diagnostics.

The tutorial deliberately does not prescribe profit, trade count, or
execution timing.

## GUI alternative

Open **MarketForge Simulator**. In the native GUI:

1. Check Environment settings for the intended root, Market Data and
   Experts directories.
2. Open **Strategy Tester** (View menu) and choose the compatible DemoEA
   from the available Expert Advisors.
3. Select EURUSD and M5. Configure the July 2, 2025 test date interval and
   the intended UTC/calendar policy and data source.
4. Review the account/simulation settings, then click **Start** in
   Strategy Tester.
5. Observe the simulation controls, logs and available results. Do not
   switch Expert Advisors or change critical paths while the run is active.

The GUI and CLI allow configuring the same underlying simulation concepts;
a fair comparison also requires equivalent effective settings.

Continue with [Strategy Tester](../simulator/strategy-tester.md),
[CLI run options](../simulator/cli.md) and [Results and compatibility](../simulator/results.md) for the complete
simulation workflow and [SDK](../sdk/index.md) to develop your own module.
