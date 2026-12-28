# Native runtime API

The installed header is `mt5/inference/runtime_api.h`.
The public interface uses C linkage, fixed-width fields and
opaque handles, with a C++ header. It is intended for compatible
native callers and an x64 build. Do not marshal it as an arbitrary
packed struct or assume a language's default layout is identical.

## Entry point and lifecycle

```cpp
const Mt5InferenceApi* api = mt5_inference_get_api();
```

Verify a non-null table and an exact ABI match with
`MT5_INFERENCE_ABI_VERSION` (1 in this release). The table has
four function pointers:

| Function | Contract |
| --- | --- |
| create(config) | Returns an opaque handle or null. |
| load_model(handle, config) | Loads/resets the model and returns a status. |
| process(handle, input, output) | Evaluates one feature vector. |
| destroy(handle) | Releases the runtime and its model/state. |

Set `struct_size` to sizeof the corresponding configuration or
input struct. Zero-initialize structures before setting fields.
Unknown create flags or an incompatible ABI/struct size cause
creation to fail. The implementation fills the output struct
and its size. Check the returned status before reading output.

The original API table remains unchanged for optional extensions:

| Export | Purpose |
| --- | --- |
| mt5_inference_model_family | Compiled backend identifier. |
| mt5_inference_feature_name | Ordered feature name after package load, or null for missing index. |
| mt5_inference_set_policy | Configure optional built-in decision policy after create. |
| mt5_inference_get_candle_api | Obtain the separate completed-candle table, version 1. |

Borrowed feature-name pointers belong to the handle and are
invalidated when the model is reloaded or the handle destroyed.
Copy strings if they must outlive the current loaded state.

## Configuration and input structures

| Structure | Main fields |
| --- | --- |
| Mt5InferenceCreateConfig | struct_size, abi_version, flags |
| Mt5ModelConfig | struct_size, model_path, metadata_path, expected_feature_count |
| Mt5InferenceInput | struct_size, timestamp_msc, features pointer, feature_count, market, position, account |
| Mt5MarketState | bid, ask, spread, tick_time_msc |
| Mt5PositionState | side, volume, open_price, stop_loss, take_profit, profit |
| Mt5AccountState | balance, equity, margin, free_margin, leverage |

The feature buffer is contiguous float32 in exact model order.
The caller owns it and keeps it valid until the synchronous
call returns. Timestamps for the vector API are milliseconds.
State values are provided by the caller; the library does not
query the broker account itself.

## Result structure

`Mt5InferenceOutput` contains struct_size, status, command,
model_output_count, a fixed array model_output of eight floats,
and inference_time_ns. Read only the number of valid model
output elements and reject an inconsistent count. Timing measures
the internal vector inference/policy path, not end-to-end EA
latency, file loading or order execution.

The command contains command_id, timestamp_msc, action, volume,
entry_price, stop_loss, take_profit and magic. Possible actions
are NONE, BUY, SELL, CLOSE and MODIFY; position sides are NONE,
LONG and SHORT. The current policy does not implement a general
order-management engine or automatic stop/limit modification.

## Status values

| Numeric value | Constant suffix | Meaning |
| --- | --- | --- |
| 0 | OK | Successful operation. |
| 1 | INVALID_ARGUMENT | Incorrect configuration/input or invalid feature/candle contract. |
| 2 | MODEL_NOT_LOADED | No usable model loaded. |
| 3 | FEATURE_COUNT_MISMATCH | Model or input feature count differs. |
| 4 | PREDICTION_FAILED | Backend load/prediction failed. |
| 5 | INTERNAL_ERROR | Unexpected implementation/backend issue. |
| 6 | NOT_READY | Valid candle consumed; no prediction yet. |

All are prefixed `MT5_INFERENCE_STATUS_`. Handle-specific
diagnostics are available from the candle extension's last_error.
Not every failure supplies a detailed backend error; retain
the returned status and operation context.

## Lifetime and threading

Do not call into a destroyed handle or unload the shared
library while any handle or API pointer is in use. Destroy
all handles before unloading. Serially own a handle in one
execution context: mutable model, policy and candle state are
not a documented thread-safe concurrent inference contract.
Use independent handles for independent streams and reset or
recreate the handle before starting an unrelated replay.

See [vector example](prediction.md) and [candle example](candles.md)
for working source-level usage.
