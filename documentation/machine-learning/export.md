# Model export and deployment

The model definition, trained weights and complete inference
artifact represent distinct contracts. A model file alone is
usually not enough to reproduce the training feature order,
class mapping or preprocessing.

## Canonical artifact layout

The Pipeline model training stage creates the canonical
model artifact consumed by Common-Py inference:

| File | Role |
| --- | --- |
| `metadata.json` | artifact_schema_version (2), framework, task, target, features, model_file, class count, technical metadata and provenance. |
| `definitions.json` | Market, feature, label, dataset, split, preprocessing and training definitions plus definition hashes. |
| `preprocessing_state.json` | Fitted preprocessing state list (empty when no transform is needed). |
| Backend model file | Learned parameters in matching backend format. |
| Additional metric files | Training/evaluation measurements when produced by the training workflow. |

The canonical loader checks file presence, artifact schema version,
metadata keys, definitions and feature-order agreement. An empty
preprocessing state is a deliberate no-transform contract, not
a replacement for a missing fitted state.

The shared ModelDefinitions contract uses canonical preprocessing
feature order; input order is significant even if an input file
has columns in a different order. A provenance record identifies
configuration, package versions, random seeds and implementation
details where recorded by the producer. Keep the complete artifact
directory together.

## Standalone output versus canonical input

In the v1.1.0 source, `mt5-train-model` and
`mt5-train-sequence-model` save model file(s) and standalone
metadata/metrics, but do not write the complete canonical
artifact schema required by `load_model_artifact`. Both
prediction commands use that canonical loader. This is a
real interface limitation: the training tools can produce trained
weights but there is no automatic conversion from their
standalone output to a canonical deployment artifact.

Prefer a model created through the compatible pipeline's
canonical training stage for prediction. Do not hand-author
a fake definitions.json or provenance file to bypass validation.
The specialized research fold runner also writes canonical
artifacts, with its own frozen preprocessor and input contract.

## PyTorch checkpoint conversion

```bash
mt5-convert-pytorch-checkpoint --input ./trusted-checkpoint.pt \
  --output ./weights.pt
```

The converter loads the input through PyTorch on CPU and extracts
the `state_dict` key when present; otherwise it writes the
loaded object. This is a checkpoint-layout helper, not ONNX
export, not a native backend conversion, and not a complete
canonical artifact creator.

It loads with `weights_only=False`. Use only a trustworthy,
authorized checkpoint; serialized PyTorch files can execute
code during loading. Do not process a checkpoint acquired
from an unknown source.

## Before native inference

1. Confirm the inference backend in the installed suite supports
   the model format, task and architecture.
2. Keep the exact trained feature order, class order, scaling
   state and compatible runtime definitions.
3. Test identical raw or already-preprocessed inputs, respecting
   the artifact contract, and compare Python and native predictions
   using a suitable numeric tolerance.
4. Verify the availability time of candle-derived features.
5. Check behavior in a simulator before considering external use.

A canonical Python artifact is not by itself proof that every
architecture or feature is supported by C++ inference. Continue
with the [Model Inference](../inference/index.md) chapter for
native loading and backend-specific contracts.

Production artifacts and model definitions remain private and
are not included in the release documentation.
