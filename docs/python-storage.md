# Python CI Storage and Wheelhouse Management

Hosted CI runners have bounded disk space. The Suite minimizes unnecessary local caches and intermediate artifacts while preserving build diagnostics and the validated wheelhouse required by the DSL compiler job.

## Storage behavior

`tools/validate_python_suite.py` constructs fresh environments for build and runtime checks and records disk usage and diagnostic logs. Temporary build directories and intermediate environments are removed when no longer needed. Required wheel archives are retained only for the downstream verification or packaging stages that consume them.

The Python base workflow retains the validated wheelhouse until the DSL dependency closure has been resolved. `tools/minimize_dsl_wheelhouse.py` then retains only the wheels selected by offline dependency resolution and emits a hash manifest. The DSL job does not download alternative wheels from an index.

## CPU-only Torch

Where PyTorch is required, the Suite prefers CPU-only packages from the official PyTorch CPU wheel index during the upstream Python build. This reduces GPU dependency weight but does not guarantee that PyTorch is absent from the validated runtime or DSL dependency closure.

## Diagnostics

Inspect each job's environment reports, validation summaries, command logs and disk-usage records. Build failure is preferred to silently deleting an artifact still needed for release validation. See [Python distributions](python-packages.md) and [DSL runtime and provenance](dsl-runtime-and-provenance.md).
