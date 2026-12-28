# Your first backtest

This learning path connects prepared market data, a compatible
Expert Advisor and the simulator's reproducible report. Use the
EURUSD historical example from [Your first market data](market-data.md)
or the earlier [first backtest](../getting-started/quick-start-backtest.md).

## Choose an EA and the exact environment

The bundled DemoEA is useful for learning the simulator. It can
place simulated trades. To diagnose integration without trading,
build the [Diagnostic EA](../sdk/expert-advisor.md) instead and
use the same market period. The independent SDK tutorial is
described in [Your first EA and indicator](sdk.md).

From the MarketForge Terminal:

```bash
mt5sim-cpp --marketforge-paths
```

Locate the actual bundled or user EA file for your release. On
Linux the default bundled example path is
`/usr/lib/marketforge/bin/eas/demo_ea.so`; on Windows with example
EAs installed it is normally `%MT5_ROOT%\Experts\demo_ea.dll`.
Check the actual location before setting the EA variable.

```bash
EA="/usr/lib/marketforge/bin/eas/demo_ea.so"
mt5sim-cpp ea info "$EA" --root-dir "$MT5_ROOT"
mt5sim-cpp ea check "$EA" --root-dir "$MT5_ROOT"
```

An ABI check establishes compatibility of the exported module
interface, not the behavior of historical trading logic.

## Run one bounded historical session

```bash
mt5sim-cpp run --ea "$EA" --root-dir "$MT5_ROOT" \
  --market-data-dir "$MT5_STORE" --market-data-provider dukascopy \
  --symbol EURUSD --timeframe M5 --calendar-mode utc \
  --start 02.07.2025 --end 02.07.2025 \
  --output-dir "$MT5_OUTPUT_ROOT/Backtests/tutorial-session"
```

Choose an unused output path if the directory already exists.
Use the Windows equivalent in the [quick start](../getting-started/quick-start-backtest.md)
when running from cmd.exe.

The end date is inclusive. The one-day replay may also need
historical warm-up data before the replay start. Check the EA's
requirements and the actual source coverage; do not assume a
different instrument has the same behavior.

## Inspect the evidence

Read the CLI completion status and the persisted `inputs.json`
and `report.json`. Check:

| Evidence | Question |
| --- | --- |
| Effective inputs | Did the EA, source, timeframe and dates match the intended run? |
| Replay diagnostics | Was historical data actually delivered? |
| Account and execution conditions | Were balance, currency, fees and slippage the intended settings? |
| Metrics and trades | Are values consistent with the EA's actual behavior? |
| Logs | Did initialization, data access or the runtime report errors? |

For the Diagnostic EA expect no EA-generated trades. For the
bundled example, examine the actual results rather than expecting
a predetermined profit or number of orders.

The report status and metrics concern a local historical replay,
not a trade confirmation from a broker.

## Reproduce the setup graphically

Open the Simulator, inspect Environment and choose the same
root, store, EA, source, symbol, timeframe and date range through
[Strategy Tester](../simulator/strategy-tester.md).
Use Single test. Match account/execution settings and calendar
policy before comparing with the CLI.

Playback controls pause and resume the selected session;
they are not equivalent to changing its initial configuration.
Use a fresh session to change a critical setting.

If the intended experiment is purely visual, Market Watch allows
historical chart replay and diagnostic indicator attachment.
An EA optimization run is not needed to verify that an EA loads.

## Change only one input at a time

For a second simulation, keep the same data and calendar but use
an explicitly chosen different date or EA parameter. Verify
the parameter name in [Inputs and metadata](../sdk/inputs.md)
rather than inventing input keys. Use a separate report destination.
Compare the two effective configurations before comparing metrics.

The purpose of this exercise is reproducible simulation. Do not
select the best-looking historical result as a trading recommendation.
Use [Results](../simulator/results.md), [Execution options](../simulator/cli.md)
and [Trading](../simulator/trading.md) for the actual contracts.
