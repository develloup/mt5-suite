# P31 – DSL release archive integrity

P30 pinned DSL source checkouts and included a deterministic ZIP in the Suite
release. P31 verifies the **inside** of that ZIP at three boundaries:

1. Immediately after `package_release()` in `run_dsl_release.py`.
2. When `marketforge.py collect` receives the downloaded Actions artifact.
3. Before `release_suite.py stage_assets` copies it into stable release assets.

An outer SHA-256 alone is insufficient: an archive could be replaced together
with an updated `summary.json`. The shared verifier enforces the P29/P30
archive contract independently of the export repositories:

- Exactly 35 uniquely named files: 32 YAML, 2 repository manifests, 1 release
  manifest; no unlisted payload, duplicate ZIP entries, unsafe paths, directories,
  symlinks, or excessive uncompressed data.
- Each repository manifest's SHA-256 matches its record in the release manifest.
- Exactly 8 PISL and 24 ORSL YAML entries; each YAML SHA-256 matches its
  repository manifest record.
- Correct manifest schemas and language identifiers.
- SHA-256 of the whole ZIP must additionally match the build cell's summary.
- The build summary also must carry the lock digest, suite version and count 32.

Validation uses only Python's standard library and reads downloaded ZIPs
without extracting them, so it does not require a working directory or the
original source checkouts. Import of the verifier is explicitly relative to
`marketforge.py` to support `python -I` in release workflows.

## Validation

```bash
python -I -m unittest discover -s tests -p test_dsl_archive_integrity_p31.py -v
python -I -m unittest discover -s tests -v
```

The existing P27/P28 checks against the canonical YAML references are still
mandatory when compiling the DSL. P31 adds an independent post-build artifact
boundary; it is not a replacement for those checks.

This patch does not trigger an Actions run or publish a release. The first real
Actions run should verify access to both locked repositories and compiler wheel
availability under the configured runner environment.
