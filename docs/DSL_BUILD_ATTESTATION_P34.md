# P34 – DSL build attestation and provenance

The P34 contract binds the **same** set of verified inputs and outputs across
DSL build, Suite assembly, and stable-release staging. The preexisting
`marketforge-<version>-dsl-configurations.zip` retains its P31 format (35
entries, 32 YAML configurations); P34 does not change the Engine input format.

## Artifacts

`run_dsl_release.py` now requires `--runtime-provenance dsl-python-runtime.json`
(the P32/P33 offline install report). Alongside the ZIP it writes:

- `dsl-python-runtime.json`: unmodified copy of the offline-install report.
- `dsl-build-attestation.json`: a deterministic JSON document with schema 1,
  Suite version and lock digest, **both** DSL repository identities and commit
  SHAs, the five Python compiler component commit SHAs, installed Python
  distribution versions, validated base environment hash, selected wheelhouse
  manifest digest, individual wheel digests, ZIP SHA-256, the two repository
  export-manifest digests, and the inner DSL release-manifest digest.

These sidecars are included in the `marketforge-dsl` CI artifact. The stable
release additionally publishes `marketforge-<version>-dsl-build-attestation.json`
and `marketforge-<version>-dsl-python-runtime.json` beside the DSL ZIP.

## Validation boundaries

1. The DSL builder first verifies the 35-entry ZIP's contents and creates the
   attestation from the **locked** DSL checkouts and the already installed,
   offline-only Python runtime.
2. `marketforge.py collect` independently reconstructs the attestation from
   `suite.lock.json`, the ZIP and the runtime report. Any missing or changed
   attestation field, compiler pin, source commit, runtime digest, wheel hash,
   or configuration file fails assembly.
3. `release_suite.py stage_assets` repeats the check before stable promotion
   and copies both provenance sidecars to the public release assets.

This means the independently downloaded release assets can be checked against
an authoritative copy of the **Suite lock**, using the stdlib-only
`tools/dsl_build_attestation.py` verifier and `package_dsl_release.py`.

**Security boundary:** SHA-256 alone does not authenticate who produced a
build. The attestation is **not signed**; its trust derives from the controlled
Suite checkout, locked source commits, the CI workflow, and the release asset
publishing permissions. A compromised CI job that could rewrite *both* lock
and attestation is not detected by this integrity check. Signing/remote
attestation is a separate future feature.

No training, strategy execution, simulator integration or additional runtime
package installation is performed by this step.
