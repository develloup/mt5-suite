# Results, exports and compatibility

<!-- release-review-required -->

> **Draft:** Review against the latest published stable release before publication.

A completed simulator run produces a record of what was simulated, not a
guarantee that the EA will behave identically in a live broker account.
Inspect run status, data selection and trade history before interpreting
performance metrics.

## Machine-readable results

The CLI and normal GUI tester runs use machine-readable JSON artifacts
under the selected output directory.

| File | Contents |
| --- | --- |
| `inputs.json` | Effective run configuration, program inputs, paths, account, symbol specifications, calendar, execution and runtime context. |
| `report.json` | Run ID, status, exit code, simulator version/commit, metric summary, artifacts and error information. |
| Log files | Optional timestamped simulator logs in the configured log directory. |

The v1.1.0 source uses run-contract schema version 12. This is an internal
JSON contract identifier, not the Suite version.

The effective EA inputs map contains known defaults and current values in
GUI tester and CLI SET workflows. CLI runs without SET retain explicit
overrides in `effective.ea_config`; do not assume every default is
materialized in `effective.effective_ea_inputs`.

The report schema contains these summary metric names:

| Field | Interpretation |
| --- | --- |
| trades / winning_trades / losing_trades | Runtime trade statistics (not count of all orders or all deals). |
| net_profit / gross_profit / gross_loss | Computed simulation profit/loss aggregates. |
| profit_factor | Gross profit relative to gross loss when defined. |
| max_drawdown / max_drawdown_percent | Maximum equity drawdown and its associated percentage. |
| initial_balance / final_balance | Initial and final realized account balances. |

Additional GUI report figures need not appear in the CLI JSON. The reported
drawdown is specifically equity drawdown, not the balance-drawdown figure.
Inspect the full account chart and history for context.

## Read a report programmatically

Example for a report that was produced in a fresh output directory:

```python
import json
from pathlib import Path

report = json.loads(Path("report.json").read_text(encoding="utf-8"))
if report["status"] != "completed" or report["exit_code"] != 0:
    raise RuntimeError(report.get("error"))
metrics = report["metrics"]
print("Run:", report["run_id"])
print("Net profit:", metrics["net_profit"])
print("Equity drawdown:", metrics["max_drawdown"])
print("Trades:", metrics["trades"])
```

This example reads results; it does not calculate strategy quality or
perform an optimization. A failed report has null metrics and an error
object. Early parser/path or output-write failures may not produce a usable
report. For GUI cancellation, examine the GUI status and history instead
of assuming a completed JSON contract exists.

## GUI Backtest and Forward

Right-click the result view to choose **Orders**, **Deals**,
**Orders + Deals** or **Bericht** (report). Orders and deals have
distinct ticket identities. The combined view helps track the request
and resulting booked execution, including comments and account balances.

The report includes more detailed runtime metrics and graphics, including:

- Bars, ticks and symbols.
- Initial balance, net/gross profit and gross loss.
- Absolute, maximum and relative balance and equity drawdown.
- Profit factor, expected payoff, recovery factor, Sharpe ratio.
- Winning/losing trades, largest and average outcomes, consecutive series.
- Account/balance history, time-grouped profit/loss, holding duration,
  MFE/MAE relationships, correlations and OnTester result.

MFE and MAE are favorable and adverse excursions during a position's
lifetime. They depend on the actual observations available during the run.
Do not infer precision from a graph if data or execution settings differ.

Use the separate Forward tab when a forward period was run. The same
result views apply to that separate interval.

## Export and archive

The context menu's **Export → HTML…** and **Export → XLSX…** create a
human-readable report and spreadsheet workbook in the selected destination.
For script processing use the JSON run contract rather than screen text.
Manual Market Watch replay is not the normal tester artifact workflow.

A GUI previous-test INI restores configuration but does not archive
binaries, model data or store files. To reproduce an important run, retain:

1. inputs.json and report.json plus logs.
2. GUI profile and SET preset if used.
3. Native program/dependency versions and checksums as appropriate.
4. MarketStore identity and exact catalog revision (CLI prints it).
5. Provider mappings, boundary files and broker symbol/configuration.
6. Any external inputs/model identity required by the EA.

Use a separate output directory or run id and directory for comparisons.
Do not interpret a stale report remaining after an earlier failed run as
evidence of success.

## Compare with MetaTrader 5

The simulator supports a native MQL5-compatible runtime surface. It is not
a copy of the MetaTrader terminal or its proprietary strategy tester.
A defensible parity comparison first aligns:

| Dimension | Match |
| --- | --- |
| Data | Same provider/native symbol, tick values, timestamp precision, data coverage. |
| Time | Same server clock, calendar, start/end and timeframe. |
| Warm-up | Same prior data and indicator initialization. |
| Program | Equivalent algorithm, parameters, supported APIs and event assumptions. |
| Account | Currency, leverage, margin mode, contract size, volume limits and costs. |
| Execution | Quote, spread, slippage/delay assumptions and order semantics. |

Compare the first divergent event, order return code or candle value
before comparing profit aggregates. Exact return values, rendering,
broker rules and event dispatch can differ for partially implemented APIs.
See [Account and trading model](trading.md) and [Troubleshooting](troubleshooting.md).
