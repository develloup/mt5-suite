# Diagnosing simulator runs

<!-- release-review-required -->

> **Draft:** Review against the latest published stable release before publication.

First isolate whether a problem belongs to the installation, program,
data, calendar, execution or result interpretation. Preserve the failing
configuration and output before changing settings.

## Startup and module loading

| Symptom | Check |
| --- | --- |
| Executable cannot be found | Managed terminal, installation diagnostic, correct operating system. |
| Library cannot load | ABI, platform/architecture, EA file, native declared dependencies and operating-system loader. |
| EA not listed | Experts directory and native library extension; for indicators use Indicators directory/tab. |
| Wrong program type | Select matching tester mode; CLI EA commands require an EA. |
| Input rejected | Inspect available descriptors with ea info or GUI Inputs; correct types and original input names. |
| Config error | Explicit TOML exists, paths are correct, calendar options not contradictory. |

```bash
mt5sim-cpp --marketforge-paths
mt5sim-cpp ea check "$EA" --root-dir "$MT5_ROOT"
mt5sim-cpp ea info "$EA" --root-dir "$MT5_ROOT"
```

For dependencies supplied outside the installed library paths, add the
corresponding `--library-path` directories to both inspection and run.
In GUI set the Libraries directory. Do not use global loader changes to
hide a mismatched runtime.

## Data and calendar

| Symptom | Check |
| --- | --- |
| No instruments | Store directory vs native archive; catalog existence and GUI filter/refresh. |
| Missing primary ticks | Correct provider and canonical/native symbol; converted coverage. |
| Ambiguous provider | Select a provider-specific dataset in the GUI or provide an explicit per-symbol mapping. |
| Missing bars or empty indicator | Required timeframe/M1 history, prior dates, sufficient warm-up. |
| Wrong candle alignment | Server timezone/offset and exported MT5 boundaries. |
| Replay begins earlier on chart | Completed historical preview before the selected UTC replay start. |

```bash
mt5-convert status --store-dir "$MT5_STORE" --source dukascopy --symbol EURUSD
mt5-convert verify --store-dir "$MT5_STORE"
```

Store verification checks structure and stored payload integrity; it does
not prove complete provider coverage or calendar parity. Use the
[Market Data validation guide](../market-data/validation.md).

## Execution and performance

| Symptom | Check |
| --- | --- |
| No orders or trades | EA conditions, dates, source quotes, configured input values and program messages. |
| Orders rejected | Return codes, price and volume constraints, permitted order mode, margin and available quote. |
| Different outcomes between runs | Effective configuration, source/revision, account, model, input preset and stress seed. |
| Slow startup | History range, store coverage and size, load of program/dependencies. |
| Slow replay | Visual mode/speed, program callbacks and inference, historical tick count. |
| Stop does not finish | Cooperative stop watchdog; program may be occupied inside a callback. |

For a focused diagnosis, run one short UTC interval with the bundled
DemoEA, no extra delay and a fresh output directory as in
[First backtest](../getting-started/quick-start-backtest.md).
Then change only one setting or replace only one program at a time.

## Report and artifact problems

The CLI reports errors with nonzero exit status. Where possible
`report.json` records a failed status and code. Typical failure categories
include invalid_configuration, market_data_missing, ea_runtime_error,
general_failure and output_write_error. An EA-load failure can be reported
as a configuration or loading error depending on when the failure occurred.

Check the actual console diagnostic as well. If the output directory was
not resolved or could not be written, there may be no report. If reporting
fails after simulation, do not treat a zero or old metric as authoritative.

## Prepare a useful issue

Provide the documented Suite version, simulator version/commit,
platform, executable, sanitized command or test profile, relevant
`inputs.json` and `report.json`, error/log excerpt, dataset source,
calendar/timeframe/date range, store revision and a minimal reproducer.

Remove private model contents, credentials, proprietary program
parameters and confidential paths from any public issue. Include only
the information needed to demonstrate the fault.
