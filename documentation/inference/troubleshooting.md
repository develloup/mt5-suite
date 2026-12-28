# Inference troubleshooting

Proceed in order: load the library, validate the artifact,
verify a simple prediction, then check feature generation
and the host. A failed stage cannot be fixed by interpreting
a later output file as success.

| Symptom | Likely contract to inspect |
| --- | --- |
| Library cannot load | Correct OS/architecture, absolute path and native dependency layout. |
| ABI mismatch / entry point missing | Matching release of runtime, library and public header. |
| Model backend mismatch | metadata.framework versus compiled family from CLI --info. |
| Invalid model artifact | schema version, model filename, ordered features, identity preprocessing state. |
| Model not loaded | Failed load/reload, backend serialization format or file missing. |
| Feature count mismatch | Native model dimensions, metadata count, actual buffer length. |
| Unsupported native feature | Candle definitions contain a Python-only factory or unsupported parameters. |
| NOT_READY | Insufficient bootstrap or nonfinite selected feature; the candle has been consumed. |
| Duplicate/out-of-order candle | Feed once, in strict UTC order; reset for a new run. |
| Chart symbol/timeframe mismatch | Match model definitions and simulator inputs exactly. |
| Timestamp ambiguity | Correct BarTimeMode/BarTimeZone; avoid converting UTC twice. |
| Non-scalar output in EA | Use prediction API or compatible single-scalar candle model; EA is not a generic multiclass adapter. |
| Unexpected BUY/SELL diagnostic | CLI legacy policy differs from model semantics; use prediction-only host. |
| Trace exists but run failed | Inspect simulator failure and final counters; discard partial output as a complete parity run. |

## Separate three versions

Inference ABI 1 is the version of the native inference function
table. Candle API 1 is the version of its separate extension.
The simulator SDK/runtime ABI is a different contract used by
EA modules. Install the matching release rather than confusing
these numbers with suite v1.1.0 or artifact schema 2.

## Avoid hiding incompatible artifacts

Do not rename model files to change serialization, remove real
preprocessing state, or copy unrelated artifact definitions.
If a native driver cannot represent the Python model, use a
supported training/export workflow and verify its outputs.
An artifact compatible with Python inference is not necessarily
compatible with native inference.

For source-side diagnosis use the DUMMY runtime to isolate the
ABI from actual backend dependencies. For model-specific errors
repeat with the correct production backend, known features,
and prediction-only execution. Capture status, library family,
feature count and last_error. If reporting a bug, supply
a neutral reproducer where possible, not a private model or
trading trace.

Related: [simulator troubleshooting](../simulator/troubleshooting.md)
and [installation troubleshooting](../troubleshooting/installation.md).
