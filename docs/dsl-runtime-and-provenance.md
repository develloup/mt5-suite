# DSL Compiler Runtime and Provenance

The DSL CI job installs its compiler runtime **offline** from wheels previously built and validated by the Suite Python base job. A fresh virtual environment is used. No package index is contacted during compiler installation.

## Offline dependency closure

The Python base build retains its validated wheelhouse and environment report. `tools/minimize_dsl_wheelhouse.py` computes the transitive wheel closure with an offline `pip` dry-run using pinned validated distribution versions. It produces `dsl-wheelhouse-selection.json` with the selected wheel hashes. Unused wheels are removed only after successful resolution. Dependencies not available from the validated wheelhouse fail the build; no network fallback or source build is allowed.

`tools/install_dsl_runtime.py` creates and installs into a fresh runtime with `--no-index` and `--only-binary=:all:`. It checks versions, the selection manifest and wheel hashes, runs `pip check`, and rejects dependencies or distributions that were not validated by the upstream Python base job. The installed distributions are recorded in `dsl-python-runtime.json` with their versions, wheel hashes and the environment-report hash.

The closure is derived from the Suite Python package contracts rather than a manually maintained minimal dependency list. Large wheels remain if they are genuinely required by those contracts; minimizing the archive does not assert that every heavy dependency can be removed.

## Build attestation

`tools/dsl_build_attestation.py` binds the Suite version and lock digest, pinned DSL source commits, compiler component commits, installed Python distributions, wheel selection and wheel hashes, the DSL archive hash, and the generated configuration manifests into `dsl-build-attestation.json`.

The builder creates the attestation after the source, runtime and configuration checks pass. `marketforge.py` verifies the same contract during artifact collection; `release_suite.py` verifies it again before stable-release staging. The stable release includes the versioned DSL ZIP, runtime report and attestation as separate assets.

The attestation is **hash-bound but not digitally signed**: its validation detects inconsistent or altered inputs within the trusted release process, but does not independently authenticate the producer. An external signing mechanism would be needed for that guarantee.

## Operational checks

```bash
python -I -m unittest discover -s tests -v
```

The test suite includes positive and negative tests for missing wheels, changed wheel hashes, distribution/version mismatches, duplicate packages, corrupt manifests and tampered DSL archives. A complete GitHub Actions build is required to validate the full hosted-runner environment.
