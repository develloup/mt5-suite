# Rebuilding and Verifying Published DSL Releases

The Suite can independently regenerate the DSL configurations from the pinned source commits and compare the outputs with a published release. The goal is to verify both the generated YAML and the byte-for-byte deterministic DSL configuration ZIP.

## Local verification

`tools/rebuild_dsl_release.py` accepts a Suite release lock, the published DSL archive, runtime report and attestation, plus a checkout root containing the pinned compiler and configuration repositories. The caller must provide the matching **already installed** offline Python runtime. The tool does not download repositories, wheels or packages.

The verifier checks the published release assets against the lock, compares installed distribution versions and provenance, verifies each checkout SHA, executes the existing locked DSL build, then compares the regenerated ZIP, runtime report and attestation with the originals. Mismatched sources, distributions, archive bytes or attestations fail the comparison; generated diagnostic files remain available for investigation.

```bash
./dsl-venv/bin/python -I tools/rebuild_dsl_release.py \
  --lock /secure/release/suite.lock.json \
  --checkout-root . \
  --published-archive /secure/release/marketforge-v1.0.0-dsl-configurations.zip \
  --published-runtime /secure/release/marketforge-v1.0.0-dsl-python-runtime.json \
  --published-attestation /secure/release/marketforge-v1.0.0-dsl-build-attestation.json \
  --output-dir /tmp/marketforge-dsl-rebuild
```

Replace all example paths with the selected release and its runtime; the output directory must be new.

## GitHub Actions verification

The manual workflow `.github/workflows/rebuild-dsl-release.yml` (**Rebuild Published DSL Release**) takes:

- `release_tag`: the published stable Suite release tag.
- `build_run_id`: the successful Suite build run containing the original validated wheelhouse artifact.

The workflow downloads the release lock and three published DSL assets, checks the tag and build run, verifies wheels against the published runtime provenance, checks out all repositories at pinned SHAs, reconstructs the offline runtime, invokes the local rebuild verifier and uploads diagnostics.

The original build-run artifacts must still be retained by GitHub Actions. When the wheelhouse expires, independent offline verification requires an archived copy of the exact validated wheels. A successful unit-test run does not replace a real published-release rebuild. See [DSL runtime and provenance](dsl-runtime-and-provenance.md).
