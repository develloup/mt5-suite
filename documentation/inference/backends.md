# Inference backends

Exactly one driver is selected when a library is built.
Selecting a model at runtime does not select or load a different
backend driver automatically. The all-backends suite distributes
separate libraries rather than one multipurpose library.

## Backend contracts

| Family | Artifact framework | Native input model format | Native evaluation |
| --- | --- | --- | --- |
| LIGHTGBM | lightgbm | LightGBM saved booster (typically model.txt) | One numeric float32 row; normal prediction, not leaf indices or SHAP values. |
| XGBOOST | xgboost | XGBoost saved model (typically model.json) | One dense float32 row, normal inference, strict output shape. |
| CATBOOST | catboost | Native saved CatBoost model (typically model.cbm) | Numeric float features only; C model-calculator output. |
| PYTORCH | pytorch | TorchScript module readable by LibTorch | CPU float32 tensor with shape (1, feature_count); tensor output flattened. |
| DUMMY | dummy | No actual weights required by the direct test interface | Arithmetic mean for deterministic diagnostics. |

DUMMY is a development/test backend. It is not a fifth
released production model family.

The common output buffer has capacity eight float values.
The drivers return native numeric predictions, not Python
`PredictionResult` class labels or a universal probability vector.
Verify the number, order, scale and meaning of each output.
The integrated inference EA further requires one finite scalar.

## Format nuances

- LightGBM calls the normal booster predictor with all iterations
  in the saved model. Match the saved model's iteration selection
  when comparing with Python.
- XGBoost uses the native predictor's normal inference result.
  The flattened output must fit the ABI capacity.
- CatBoost calls the numeric model calculator; models requiring
  categorical, text or embedding inputs are rejected. Raw model
  values must not automatically be interpreted as probabilities.
- PyTorch uses `torch::jit::load` and invokes forward on a CPU
  tensor. An ordinary Python checkpoint or state_dict saved with
  torch.save is not a TorchScript module. Returning a tuple or
  other non-tensor type is unsupported. The runtime does not
  automatically reshape rows into recurrent sequence windows.

The Python trainer can create model files whose native use
requires additional supported export steps. A matching filename
extension does not prove a matching serialization format.

## Build-time selection

For a standalone source build, choose exactly one:

```text
-DMT5_INFERENCE_MODEL=LIGHTGBM
-DMT5_INFERENCE_MODEL=XGBOOST
-DMT5_INFERENCE_MODEL=CATBOOST
-DMT5_INFERENCE_MODEL=PYTORCH
```

The selected native dependencies and headers must be available.
Use the release build and SDK tooling for the pinned native
dependency set; do not substitute a different library version
merely because it has the same basename.

`MT5_INFERENCE_BUILD_ALL_MODELS` enables the multi-build
qualification/release path in this source. It produces separate
single-backend build trees. See [SDK deployment](deployment.md).

At runtime, verify family using `mt5-inference-cli --info`
with an explicit `--library`. Choose the correct library before
loading the EA. Switching the backend requires a separate
compatible library/process configuration, not a model parameter.
