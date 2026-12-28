# Inference diagnostics and parity

Validation should progress from library load, to model load,
to fixed-vector predictions, then completed-candle feature
parity and finally simulator replay. Each check establishes
a different part of the contract.

## Standalone CLI

```bash
mt5-inference-cli --library "$INFERENCE_LIB" --info
mt5-inference-cli --library "$INFERENCE_LIB" \
  --model "$MODEL_DIR" --features 0.1,0.2,0.3
```

The vector example assumes exactly three features. Select
known values in the trained order. CLI exits 0 on success,
2 for reported usage errors and 1 for reported runtime/load failures.
Provide valid comma-separated numeric tokens; malformed numbers
can fail conversion before the normal status path.
The CLI is a diagnostic program rather than a batch predictor
or performance benchmark.

## MarketStore analysis harness (source build)

The production Suite build disables MT5_INFERENCE_BUILD_ANALYZE;
this utility belongs to an optional inference source build with
Common C++ enabled, not the managed v1.1.0 runtime command list.

`mt5-inference-analyze` checks native library identity and
indexed MarketStore access. It does not load a model or feed
the counted rows into its feature/decision engine. It reports
these remaining paths as pending.

```bash
mt5-inference-analyze --library "$INFERENCE_LIB" \
  --store-dir "$MT5_STORE" --source dukascopy \
  --symbol EURUSD --timeframe M5 --years 2025 \
  --input candles
```

| Option | Role |
| --- | --- |
| --library | Required native inference library path. |
| --store-dir, --source | Indexed store and provider identity. |
| --symbol, --timeframe | Series identifier and candle timeframe. |
| --years | Comma-separated year list. |
| --input | candles or ticks; select count input kind. |
| --revision | Optional nonnegative catalog revision, defaults latest. |
| --list-files | Reports that indexed store has no individual input files to list. |

The harness checks that the tick dataset is registered for
the chosen source and symbol even when counting candles.
A successful count establishes its data-access boundary,
not the EA's actual candle/calendar alignment.

## EA trace format

Set PredictionTrace to an explicit path and TradingEnabled=false
as in the [simulator example](integration.md). The CSV contains:

| Column | Meaning |
| --- | --- |
| bar_time_utc | Candle opening Unix seconds. |
| bid_open, bid_high, bid_low, bid_close | Original completed bid candle. |
| phase | bootstrap or live. |
| status | 0 = success, 6 = NOT_READY. |
| prediction | Scalar native output on successful rows. |
| Remaining columns | Double feature values in artifact order. |

Retain bootstrap rows; dropping them prevents reconstruction
of rolling state. Prediction availability is the closing event,
not the opening timestamp in the trace.

## Source parity checker

If using the inference source checkout, its
`tools/check_candle_parity.py` script compares a complete
trace to the original Common-Py feature operators and a
LightGBM Booster. It needs numpy, pandas, Common-Py and LightGBM.

```bash
python tools/check_candle_parity.py \
  --artifact "$MODEL_DIR" --trace "$PWD/prediction-trace.csv"
```

The checker requires an identity-preprocessing LightGBM
artifact, unique chronological timestamps and at least one
successful prediction; statuses other than 0 and 6 are errors.
It reconstructs features from the original bid OHLC and
definitions and checks the metadata order. On successful
trace rows it checks features with relative/absolute tolerance
1e-10 and predictions with rtol 1e-6 / atol 1e-7.
It casts reference inputs to float32 before calling the
booster so prediction precision matches the ABI.

This script is a source-side diagnostic, not a shipped standalone
CLI for all four backends. It compares rows marked successful;
it does not independently prove that every possible ready row
was emitted by the EA, validate trading decisions, or simulate
fills. Examine warm-up counts, expected periods and missing
observations separately.

## Establish evidence

For other backends, compare the exact native output with the
corresponding Python model's native prediction contract on
fixed vectors, including output transformation/iteration
selection. A classifier's Python decoded label may not equal
the native raw numeric output.

Preserve model and library hashes, feature definition/order,
data source/revision, calendar, trace and test results. Measure
timing separately from correctness. Use matching releases and
do not select a model or threshold using the same trace that
is meant to serve as independent validation.
