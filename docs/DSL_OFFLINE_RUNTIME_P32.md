# P32 – Offline DSL compiler runtime

The `dsl` job runs **only validated Suite wheels** and their resolved runtime
requirements.  It no longer contacts a Python package index.

## Provenance and input selection

`build-python.yml` retains `validation/run/wheelhouse/` **only** for the Linux
base-profile job with the same Python version as the Suite tool interpreter.
All other matrix cells still remove wheelhouses to control disk use.  The
existing Python artifact now contains the full, already validated wheelhouse
and the existing `environment.json` / five project wheels.

`build-suite.yml` downloads that exact Python artifact and calls
`tools/install_dsl_runtime.py` to:

1. Inspect the base runtime report and reject missing/duplicate packages.
2. Check all wheel versions against the validated base environment.
3. Create a **new**, isolated virtual environment.
4. Install five Suite wheels plus their dependencies using pip `--no-index`,
   `--only-binary=:all:`, with all baseline distribution versions constrained.
5. Run `pip check` and `pip inspect`, rejecting unknown or mismatched versions.
6. Write a `dsl-python-runtime.json` audit file with SHA-256 hashes for every
   supplied wheel and the validated baseline environment report.

The DSL gate runs with `dsl-venv/bin/python -I`; the audit is preserved as a
separate CI artifact `marketforge-dsl-runtime`.  The 35-file DSL release ZIP
contract remains unchanged.

## Failure policy

Missing wheels, unexpected versions, ambiguous distributions, non-offline
install attempts, dependency conflicts, and unknown installed distributions
**fail the DSL job**.  The release assembly still depends on the successful
DSL job.  No fallback to PyPI is permitted.

## Operational trade-off

Preserving the full base-profile wheelhouse may increase artifact size and CI
transfer time, especially where CPU-only PyTorch is a base dependency. This
first patch favors correctness and full offline reproducibility; a later
optimization may extract a minimized, fully resolved DSL-only wheelhouse from
that validated input, while retaining dependency and hash verification.
