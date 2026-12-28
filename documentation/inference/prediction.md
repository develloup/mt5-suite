# Vector prediction from C++

Use the vector interface if features have already been computed
in model order. The library does not look up named columns in
the hot path, load historical data or fit feature transforms.

## Minimal prediction-only client

The following example works with the DUMMY build from
[First native prediction](quick-start.md), or with a separately
supplied compatible three-feature artifact if the corresponding
library is selected. Save as `predict.cpp`.

```cpp
#include <mt5/inference/runtime_api.h>
#include <array>
#include <cmath>
#include <iostream>
#include <memory>

int main(int argc, char** argv) {
    const auto* api = mt5_inference_get_api();
    if (!api || api->abi_version != MT5_INFERENCE_ABI_VERSION)
        return 1;

    Mt5InferenceCreateConfig create{};
    create.struct_size = sizeof(create);
    create.abi_version = MT5_INFERENCE_ABI_VERSION;
    create.flags = MT5_INFERENCE_FLAG_PREDICTION_ONLY;

    std::unique_ptr<void, decltype(api->destroy)>
        handle(api->create(&create), api->destroy);
    if (!handle) return 2;

    const std::array<float, 3> values{0.1F, 0.2F, 0.3F};
    Mt5ModelConfig model{};
    model.struct_size = sizeof(model);
    model.model_path = argc > 1 ? argv[1] : nullptr;
    model.expected_feature_count = values.size();
    if (const auto status = api->load_model(handle.get(), &model);
        status != MT5_INFERENCE_STATUS_OK) {
        std::cerr << "load status=" << status << '\n';
        return 3;
    }

    Mt5InferenceInput input{};
    input.struct_size = sizeof(input);
    input.timestamp_msc = 1751414400000LL;
    input.features = values.data();
    input.feature_count = values.size();

    Mt5InferenceOutput output{};
    const auto status = api->process(handle.get(), &input, &output);
    if (status != MT5_INFERENCE_STATUS_OK ||
        output.model_output_count == 0 ||
        output.model_output_count > MT5_INFERENCE_MODEL_OUTPUT_CAPACITY ||
        output.command.action != MT5_TRADING_ACTION_NONE)
        return 4;

    for (std::uint32_t i = 0; i < output.model_output_count; ++i) {
        if (!std::isfinite(output.model_output[i])) return 5;
        std::cout << output.model_output[i] << '\n';
    }
}
```

For the isolated Linux source build, from the repository root
with predict.cpp in the working directory:

```bash
g++ -std=c++23 -Iinclude predict.cpp -Lbuild-dummy \
  -lmt5_inference -Wl,-rpath,"$PWD/build-dummy" -o predict
./predict
```

The DUMMY result is approximately 0.2. The sample leaves
market/position/account fields zero because it explicitly
disables policy interpretation. If supplying real state or a
different model, use actual inputs and feature count instead
of the demonstration constants.

## Loading from a package

When supplying a directory, expected_feature_count must match
the artifact or can be zero to use package count. The caller must
still allocate and pass the correct number. For diagnostics,
iterate `mt5_inference_feature_name(handle, i)` for every expected
index; the returned names are in metadata order.

Keep one loaded handle for repeated calls; reload only when
the model or processing contract changes. Do not use the vector
example with a forming candle's features or reorder feature
columns based on alphabetical names.

A classifier may return a probability, raw score or several
numeric outputs depending on backend and training objectives.
Interpret them against the exact artifact rather than the
example's arithmetic mean. A successful status is not by itself
a guarantee of finite, meaningful trading outputs.

If you want the native runtime to compute supported features
automatically, use the [completed-candle extension](candles.md).
