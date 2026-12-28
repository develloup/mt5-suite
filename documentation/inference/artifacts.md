# Native model artifact contract

The native directory loader accepts the original canonical
artifact created by a compatible pipeline's model.train stage.
A separate inference package or duplicate feature manifest
is not required for a supported artifact.

## Directory contents

```text
model-directory/
    metadata.json
    definitions.json
    preprocessing_state.json
    model.txt                 (example: LightGBM)
    metrics.json              (when produced by training)
```

The vector interface validates the metadata and preprocessing
state and the named model file. The candle extension additionally
requires definitions.json. It does not need the metrics file.

A minimal illustration of the fields examined by the directory
loader (not a complete trainable or canonical Python model):

```json
{
  "artifact_schema_version": 2,
  "framework": "lightgbm",
  "model_file": "model.txt",
  "features": ["example_change", "example_range"]
}
```

Use the real files produced by your model workflow. Do not copy
this illustrative metadata over an existing trained artifact.

| Field/check | Native requirement |
| --- | --- |
| artifact_schema_version | Integer 2. |
| framework | Matches the compiled family, compared case-insensitively. |
| model_file | A filename within the directory; the referenced regular file must exist. |
| features | Ordered, nonempty string list, up to 4096 elements; names must be nonempty. |
| expected_feature_count | Zero means derive from package; otherwise must equal metadata count. |
| preprocessing_state.json | A JSON array containing no processors, exactly the identity transform. |
| definitions.json | For candle inference: definitions schema 2 with market and supported feature items. |

Vector loading does not prove that the declared names describe
actual model semantics, nor does it fully validate Python
provenance and definitions. The backend checks the native
feature count where its interface provides that information.
The candle feature loader also rejects duplicate or hidden
metadata features and unsupported definitions.

## Identity preprocessing only

Native inference in this release does not apply the Python
standard, robust or min-max scalers. It rejects a package with
nonempty preprocessing state rather than silently ignoring
the transforms. Preserve the actual artifact state. Replacing
a fitted scaler with an empty array would change the model's
meaning and is not a valid export process.

Use a compatible model deliberately trained on a supported input
contract without a saved transformation. If you have an externally
processed input vector, the direct-file interface can be used
only with a caller that owns and verifies the entire feature and
preprocessing contract.

## Direct file interface

Existing native callers can pass a direct model file path to
`Mt5ModelConfig.model_path`. They must provide a positive
expected feature count where the driver requires it and manage
the feature order themselves. This path does not populate
artifact-derived feature names or enable candle features.
`metadata_path` is retained in the ABI; do not rely on it as an
alternative to the canonical directory contract.

For the artifact path, preserve the complete directory and record
its producer/release, model hash and input definitions. Reloading
a handle clears previous model/candle state; after a failed
reload do not continue predicting with the old model.

Model tooling's specification schema and the simulator's ABI
version are independently versioned. See [model definitions](../machine-learning/model-definitions.md)
and [ML export](../machine-learning/export.md).
