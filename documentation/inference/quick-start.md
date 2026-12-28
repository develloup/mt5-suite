# First native prediction

The quickest runtime diagnostic is to ask the inference CLI to
load one chosen backend library and report its ABI and model family.
No model data is needed for this check.

## Select the native library

For the managed runtime layout, select the library from
`Libraries/Inference/<family>/` under the installed runtime root.
The file is `libmt5_inference.so` on Linux or `mt5_inference.dll`
on Windows. All four variants have the same basename; select
one directory explicitly rather than relying on a global search path.

For example, set `INFERENCE_LIB` to the absolute path of your
installed LightGBM library and run:

```bash
mt5-inference-cli --library "$INFERENCE_LIB" --info
```

Expected ABI and family when that library is selected:

```text
Inference ABI       : 1
Model family        : LIGHTGBM
```

On Windows, with the appropriate runtime dependencies available:

```powershell
mt5-inference-cli.exe --library "$env:INFERENCE_LIB" --info
```

A successful information query proves library loading and the ABI
entry point, not the compatibility of a trained model.

## Predict with your own artifact

Set `MODEL_DIR` to a compatible model artifact directory.
Choose the actual feature count/order from its metadata. The
following command is an invocation form for a three-feature
artifact, not a released model:

```bash
mt5-inference-cli --library "$INFERENCE_LIB" \
  --model "$MODEL_DIR" --features 0.1,0.2,0.3
```

The CLI prints the native output elements and a diagnostic trading
action, volume, entry price and inference time in nanoseconds.
It uses synthetic market/account values and the default runtime
policy. It does not submit trades or read MarketStore data.
The input vector is supplied directly; it does not compute
features from a candle file.

The model and backend must match. See the [artifact contract](artifacts.md)
for the identity-preprocessing restriction and the [policy guide](policy.md)
before interpreting a diagnostic trading action.

## Reproducible smoke test without trained weights

Developers with the inference source can build the deterministic
DUMMY backend in an isolated build directory. This is a test
backend, not part of the four production-backend selection.
Use a C++23-capable toolchain with timezone database support.

```bash
cmake -S . -B build-dummy \
  -DMT5_INFERENCE_MODEL=DUMMY \
  -DMT5_INFERENCE_BUILD_ANALYZE=OFF
cmake --build build-dummy --parallel
ctest --test-dir build-dummy --output-on-failure
```

Run from the inference repository root. Example Linux command:

```bash
./build-dummy/mt5-inference-cli \
  --library ./build-dummy/libmt5_inference.so --info
./build-dummy/mt5-inference-cli \
  --library ./build-dummy/libmt5_inference.so --features 0.1,0.2,0.3
```

DUMMY requires a positive feature count but no weight file.
It calculates the arithmetic mean of the input vector.
For these inputs the model output is approximately 0.2,
with one output and a NONE trading action under the legacy policy.
Timing varies by execution environment.

The developer test build does not replace the installed
production libraries. Continue with [vector prediction](prediction.md)
for a direct API example.
