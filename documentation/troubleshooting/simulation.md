# Diagnosing backtests and charts

## Establish a known baseline

Start with the exact installed release, a compatible bundled DemoEA (when installed), and a short EURUSD interval known to contain converted ticks and required history. Use the [first backtest](../getting-started/quick-start-backtest.md) with an unused output directory. Set source and calendar explicitly. Do not compare a short demonstration to a long proprietary strategy and expect the same trades.

If the baseline fails, check runtime and market data before debugging your strategy. If only your own module fails, continue with [native user programs](native-programs.md).

## Backtest failure decision table

| Observation | Inspect next |
| --- | --- |
| Cannot open EA or invalid program | Actual binary, program type, SDK/ABI, dependencies and architecture |
| Wrong default parameters | Effective descriptors, preset and CLI overrides |
| Config error | Effective TOML, paths and calendar settings |
| No matching source | MarketStore location, instrument mapping, explicit provider |
| No replay ticks | Selected dates and tick coverage, including source identity |
| EA reports insufficient history | Required timeframes and earlier warm-up periods |
| Execution aborted | First diagnostic from program/host, returned status and report |
| No report file | Output resolution, permissions, free space and early initialization failure |
| Report exists with failed status | Read failure code/log; do not interpret as a completed run |
| Zero trades in completed report | EA gating, quotes, order attempts, account settings and return codes |

Check module loading independently (Bash, set EA to your actual module):

```bash
mt5sim-cpp ea check "$EA" --root-dir "$MT5_ROOT"
mt5sim-cpp ea info "$EA" --root-dir "$MT5_ROOT"
```

Add the same explicit dependency directories as required for the planned run. Check declared input names and types against the effective configuration.

## Replay versus warm-up

The chosen test start is the requested replay start, not necessarily the first timestamp displayed in a chart. Prior bars may be loaded for history and initialization.

1. Inspect the actual interval and calendar.
2. Check that the selected timeframe AND any additional history series used by the EA are available.
3. Inspect loaded bar history and event timestamps. Do not confuse broker-local bar times with UTC tick times.
4. If the strategy uses completed bars, verify that it does not consume an unfinished observation as a historical final bar.
5. Repeat with sufficient history while keeping the evaluation interval unchanged.

A successful market-data verification cannot tell whether a particular algorithm has enough lookback.

## Successful run but no trades

Distinguish these cases before changing trading parameters:

- **No callbacks or quotes:** check initialization result, data and actual replay interval.
- **No signals:** instrument/timeframe guard, indicator readiness, lookback, thresholds, session rules and model predictions.
- **Signal but no submission:** check program state and gating conditions; log why the program stops before requesting an order.
- **Request rejected:** inspect the returned code and the effective symbol/account specifications.
- **Orders or positions but no expected deal:** inspect execution/report events and position management logic.

Record timestamps, effective inputs and the first relevant order diagnostic, not just aggregate profit or deal count. Symbol digits, point, tick size, allowed volume step, filling mode, stop constraints and margin assumptions can change results even when strategy logic is identical. See [account and trading model](../simulator/trading.md) and [SDK trading](../sdk/trading.md).

## GUI and CLI disagree

Compare the GUI test profile and CLI effective inputs rather than assuming defaults are shared.

| Setting | Comparison |
| --- | --- |
| Program | Same module file, ABI and dependencies |
| Inputs | Same SET/INI values, including overrides |
| Market | Same root, source, native identity and timeframe |
| Period | Same replay dates, calendar and warm-up |
| Execution | Same balance, currency, leverage, costs, lot settings and stress assumptions |
| Run mode | Single test versus optimization/forward contexts |
| Outputs | Current run evidence, not previous output or incomplete trace |

First make a single non-optimization run comparable. Only then change visualization or optimization. See [Strategy Tester](../simulator/strategy-tester.md) and [simulator configuration](../simulator/configuration.md).

## The run is unexpectedly slow

Differentiate loading/history startup, callback processing, inference and visual display. Compare a short fixed interval with no extraneous visual work and a known minimal EA; repeat with the same store revision. A different tick count or timeframe can dominate runtime comparisons.

If the run is being stopped, wait for cooperative cancellation. A module performing long work inside a callback may delay return to the simulator. Do not assume forcefully closing the process will leave a complete report.

## Results cannot be interpreted

Use the process return status, logs, effective `inputs.json` and `report.json` together. An early failure can prevent report creation; a partial trace is not a final simulation report. Inspect failed report categories in [simulator troubleshooting](../simulator/troubleshooting.md).

When comparing runs, preserve identical input definitions, provider, calendar, account conditions and stress seed as appropriate. A difference may be legitimate; document the single changed factor and measured observations before concluding that there is a runtime defect.
