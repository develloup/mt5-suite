# EA and simulator integration

The Suite provides the native `model_inference_ea` simulator
module (ModelInferenceEA). It dynamically obtains the
simulator-loaded inference library's symbols. The module
is distinct from a native model backend and from a trained
artifact. Use matching release binaries and SDK.

## Prediction replay

Set paths to the installed EA module, the selected backend's
library directory and your own artifact. The native filename
is model_inference_ea.so on Linux / model_inference_ea.dll
on Windows. Use an artifact with a supported candle graph
and one finite scalar output. Use the actual model's symbol
and timeframe rather than assuming it supports EURUSD/M5.

The following invocation form demonstrates prediction-only
replay for your own compatible EURUSD M5 artifact:

```bash
mt5sim-cpp run --root-dir "$MT5_ROOT" \
  --market-data-dir "$MT5_STORE" --market-data-provider dukascopy \
  --ea "$INFERENCE_EA" --library-path "$INFERENCE_LIB_DIR" \
  --symbol EURUSD --timeframe M5 --calendar-mode utc \
  --start 02.07.2025 --end 02.07.2025 \
  --ea-config "ModelDirectory=$MODEL_DIR" \
  --ea-config TradingEnabled=false \
  --ea-config BarTimeMode=utc \
  --ea-config "PredictionTrace=$PWD/prediction-trace.csv" \
  --output-dir "$MT5_OUTPUT_ROOT/Backtests/inference-example"
```

The release contains tools, not that trained artifact. Verify
available history and coverage and choose a new output directory.
Use the same explicit dependency path when inspecting the
EA through the simulator. The GUI can use the installed program
and its declared input values; see [program configuration](../simulator/programs.md).

## EA program inputs

| Input | Meaning |
| --- | --- |
| ModelDirectory | Required path to original model artifact. |
| PredictionTrace | Optional CSV path; overwritten on every run. |
| TradingEnabled | Defaults true; explicitly set false for prediction verification. |
| DirectionFeature | Artifact feature name providing continuation direction (when trading is enabled). |
| ProbabilityBand | Neutral half-width around 0.5; valid [0,0.5). |
| TradeVolume | Fixed lots for the specialized adapter; must match symbol min/max/step. |
| HoldingBars | Exit after this many subsequent observed completed bars, positive integer. |
| MagicNumber | Positive position ownership identifier. |
| SlippagePoints | Maximum deviation in points, nonnegative. |
| BarTimeMode | utc, fixed-offset or timezone. |
| BarTimeZone | IANA historical broker zone for timezone mode. |
| BarUtcOffsetSeconds | Broker minus UTC in seconds, only for fixed-offset mode. |

The module's defaults are not validated trading settings for
a user's model. In particular, its trading mode expects a
binary continuation/reversal probability, not a signed return
or an arbitrary classifier output. It does not infer a
direction feature from the target name.

## Completed-bar processing

On initialization the EA binds the simulator runtime API,
requires CopyRates and current chart symbol/timeframe callbacks,
and loads the dependency's inference ABI and candle extension.
Chart symbol/timeframe must match definitions.market.

On ticks it uses shift 1 to detect a newly closed candle and
requests the required history plus one candle through CopyRates.
The forming candle is excluded. It normalizes timestamps to
UTC, passes oldest-first bars once each, and requires overlap
on catch-up; if the retained history cannot cover a gap, it
fails instead of inventing bars.

Bootstrap bars initialize features and are included in trace;
only the latest closing bar can make a first live decision.
Catch-up bars update state, but only the most recent closed
bar may open a position at the executable tick.
NOT_READY consumes history without a prediction.

UTC mode assumes CopyRates timestamps are already UTC.
Fixed-offset mode subtracts broker-minus-UTC seconds.
Timezone mode maps historical civil times through the selected
zone; ambiguous or nonexistent DST times are rejected.
Do not apply a second shift to UTC prices. The chosen simulator
calendar and clock contract determine which conversion is needed.

## Specialized execution mode

When explicitly enabled, the EA uses a probability above
0.5 + ProbabilityBand to follow the sign of DirectionFeature,
and below 0.5 - ProbabilityBand to oppose it. Equality and the
intermediate range are neutral (strict inequalities, unlike
the generic runtime policy). A zero direction does not enter.

The adapter requires a flat ownership state on initialization,
does not adopt an earlier session's positions, and does not
open if any position already occupies the symbol. It identifies
its own position by symbol and MagicNumber, submits market
requests at the executable bid/ask, and checks accepted
retcodes and ownership. It counts subsequent completed bars
for holding duration even when another prediction is not ready.
It closes owned positions on the holding limit or on normal
deinitialization when managing a position. No automatic
stop-loss or take-profit strategy is defined by this adapter.

Order errors, invalid output contracts, missing retained
history and feature failures are propagated to the simulator.
Check the run result and final counters, not just the presence
of a CSV or an earlier successful prediction.

Use prediction-only mode first, check [parity](parity.md),
and treat trading tests as separate simulation experiments.
