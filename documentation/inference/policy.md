# Prediction and trading policy

A model prediction is not intrinsically a trading signal.
A signed price forecast, a raw class score and a continuation
probability have different meanings. The native runtime
provides optional interpretation without owning order execution.

## Prediction-only mode

Set `Mt5InferenceCreateConfig.flags` to
`MT5_INFERENCE_FLAG_PREDICTION_ONLY`. The result always includes
the native model output on success and a NONE command.
The host owns signal interpretation, execution and position lifecycle.
This is the recommended starting mode for verification.

Without the flag, the legacy unconfigured decision engine
interprets the first numeric output as a signed signal, with
thresholds -0.25 and +0.25 inclusive at the extremes.
It has a fixed reference entry volume. These are legacy
diagnostic defaults, not generally valid model-specific settings.

## Configurable policy

Call the optional export `mt5_inference_set_policy` after create
and before processing. Fill the struct_size field and select:

| Setting | Meaning |
| --- | --- |
| signal_mode | MT5_SIGNAL_MODE_SIGNED or MT5_SIGNAL_MODE_DIRECTIONAL_PROBABILITY. |
| output_index | Index of model output to interpret. |
| direction_feature_index | Input feature index for directional probability. |
| lower_threshold, upper_threshold | Finite values, lower strictly less than upper. |
| entry_volume | Finite positive nominal order request volume. |

A signed signal at or above upper requests positive direction;
at or below lower requests negative direction. A directional
probability requires thresholds within [0,1] and interprets
a bounded output relative to the sign of the selected input
feature: upper follows its direction, lower opposes it.
Intermediate values, invalid/out-of-range signal, missing
index or zero/nonfinite direction produce no action.

The direction index must be resolved from the ordered artifact
contract rather than hardcoded from a previous model. The actual
unit and meaning of both probability and direction must match
the host policy.

## Position-aware commands

| Requested direction | Flat | Existing aligned position | Opposite position |
| --- | --- | --- | --- |
| Positive | BUY at current ask reference | NONE | CLOSE existing position |
| Negative | SELL at current bid reference | NONE | CLOSE existing position |
| Neutral | NONE | NONE | NONE |

The decision engine does not atomically reverse an opposite
position; it returns CLOSE, leaving execution and a later
entry decision to the caller. The host must supply its actual
position and tick state to the vector API.

No command guarantees a fill, margin availability, stop
placement or acceptable exposure. The policy does not calculate
account-specific lot sizing or trade risk. For historical
execution verification use the simulator and correct bid/ask,
commission, slippage and position rules.

The provided model-inference EA uses prediction-only mode
internally and implements a separate, specialized continuation
probability adapter. Its threshold boundary semantics differ
from this generic policy. See [EA integration](integration.md).
