# Completed-candle inference

The optional candle interface keeps causal feature history
inside the native handle. It is separate from the vector API,
and is available through `mt5_inference_get_candle_api()`.
Load a compatible artifact directory before enabling it.

| Method | Meaning |
| --- | --- |
| enable(handle) | Validate definitions and initialize a fresh feature graph. |
| info(handle, out) | Obtain required symbol, timeframe, history_bars and feature_count. |
| push(handle, candle, features, capacity, out) | Consume one completed candle, write ordered float64 diagnostic features, and predict when ready. |
| last_error(handle) | Handle-owned diagnostic text. |

The extension's api_version is 1. The input `Mt5InferenceCandle`
contains struct_size, `open_time_utc` in **Unix seconds** and
bid open/high/low/close as doubles. This is not the vector
API's millisecond timestamp. Internally the candle path converts
opening seconds to milliseconds for prediction.

## Feeding the stream

- Feed completed bid candles oldest first, exactly once.
  A forming candle must never be supplied.
- Use strictly increasing UTC opening timestamps, finite OHLC
  and valid high/low bounds.
- Check artifact symbol and timeframe against the source before
  feeding; neither is carried in the per-candle struct.
- Keep the feature-output buffer at least feature_count doubles.
- NOT_READY is normal during warm-up or nonfinite features.
  It consumes that candle and must not be retried.
- On successful prediction the runtime converts the ordered
  features to finite float32. Inspect model_output_count and status.

history_bars is the dependency-derived history requirement for
emitted model features, not a promise that every future row
becomes ready. A zero denominator or unavailable rolling rank
can still cause NOT_READY. The runtime checks ordering, not exact
timeframe cadence; gaps are not interpolated. The caller must
ensure suitable candle coverage and the intended gap policy.

The candle path does not populate actual market/position/account
state for its internal call. Use prediction-only mode and
implement execution decisions in the host instead of acting on
a default policy with zero market state.

## Independent test fixture

The following files describe a deliberately synthetic DUMMY
fixture for testing the candle API. No real model is trained
or shipped. Only use this with the DUMMY library, never a
production backend. Create directory `dummy-candles` with:

`metadata.json`:

```json
{
  "artifact_schema_version": 2,
  "framework": "dummy",
  "model_file": "dummy.bin",
  "features": ["change"]
}
```

`definitions.json`:

```json
{
  "schema_version": 2,
  "market": {"symbol": "TESTFX", "timeframe": "M1"},
  "features": {
    "items": [
      {
        "id": "change",
        "factory": "feature.momentum",
        "params": {"period": 2, "source": "bid_close"}
      }
    ]
  }
}
```

`preprocessing_state.json`:

```json
[]
```

Create an empty `dummy.bin` file alongside these files. The
dummy backend does not read weights; the directory loader
still requires the named regular file. This fixture is only
the native contract subset, not a full pipeline artifact.

Save as `candle_demo.cpp`:

```cpp
#include <mt5/inference/runtime_api.h>
#include <iostream>
#include <memory>
#include <vector>

int main() {
    const auto* api = mt5_inference_get_api();
    const auto* candles = mt5_inference_get_candle_api();
    if (!api || api->abi_version != MT5_INFERENCE_ABI_VERSION ||
        !candles || candles->api_version != 1) return 1;

    Mt5InferenceCreateConfig create{
        sizeof(Mt5InferenceCreateConfig),
        MT5_INFERENCE_ABI_VERSION,
        MT5_INFERENCE_FLAG_PREDICTION_ONLY
    };
    std::unique_ptr<void, decltype(api->destroy)>
        h(api->create(&create), api->destroy);
    if (!h) return 2;

    Mt5ModelConfig cfg{};
    cfg.struct_size = sizeof(cfg);
    cfg.model_path = "dummy-candles";
    if (api->load_model(h.get(), &cfg) != MT5_INFERENCE_STATUS_OK ||
        candles->enable(h.get()) != MT5_INFERENCE_STATUS_OK) {
        std::cerr << candles->last_error(h.get()) << '\n';
        return 3;
    }
    Mt5InferenceCandleInfo info{};
    if (candles->info(h.get(), &info) != MT5_INFERENCE_STATUS_OK)
        return 4;
    std::cout << info.symbol << ' ' << info.timeframe
              << " history=" << info.history_bars << '\n';

    std::vector<double> features(info.feature_count);
    for (int i = 0; i < 5; ++i) {
        const double price = 100.0 + i;
        Mt5InferenceCandle bar{
            sizeof(Mt5InferenceCandle),
            1751414400LL + i * 60,
            price, price + 0.1, price - 0.1, price
        };
        Mt5InferenceOutput out{};
        const auto status = candles->push(
            h.get(), &bar, features.data(), info.feature_count, &out);
        if (status == MT5_INFERENCE_STATUS_NOT_READY) {
            std::cout << "warmup\n";
        } else if (status == MT5_INFERENCE_STATUS_OK &&
                   out.model_output_count == 1 &&
                   out.command.action == MT5_TRADING_ACTION_NONE) {
            std::cout << features[0] << " -> " << out.model_output[0] << '\n';
        } else {
            std::cerr << candles->last_error(h.get()) << '\n';
            return 5;
        }
    }
}
```

Compile as in the [vector example](prediction.md), linking the
isolated DUMMY library. Expected result:

```text
TESTFX M1 history=3
warmup
warmup
2 -> 2
2 -> 2
2 -> 2
```

The example establishes causal warm-up behavior and the feature
order on a known input. The output is not a market prediction.
For production artifact compatibility see [native features](features.md).
