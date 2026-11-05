# P36: Independent CI rebuild of a published DSL release

P36 closes the initial PISL/ORSL release reproducibility milestone. It adds the
manual GitHub Actions workflow **Rebuild Published DSL Release** and a standard-
Python-library preflight script. It does not alter the DSL compiler, the
existing engines, the release ZIP, or release publication.

## Inputs and prerequisites

1. `release_tag`: a **published stable** MarketForge Suite tag, such as `v1.0.0`.
   The checked-out tag must equal `suite.lock.json`'s `suite_commit`.
2. `build_run_id`: the numeric GitHub Actions run ID of the **successful**
   `Build Suite` or `Release Suite` run that produced this stable release's
   validated Linux/tool-Python/base Wheelhouse. Locate the run in the Actions
   UI; do not use an unrelated build with only the same version number.
3. `SUITE_READ_TOKEN` if any pinned repository is private. The workflow uses
   the same cross-repository checkout credential as the main Suite build.
4. The release must contain `suite.lock.json`, `marketforge-<version>-dsl-
   configurations.zip`, `marketforge-<version>-dsl-python-runtime.json` and
   `marketforge-<version>-dsl-build-attestation.json`.
5. The original build run's `marketforge-python-<linux-runner>-<tool-python>-
   base` artifact must still be retained by GitHub Actions. It is **not** a
   public release asset; if artifact retention has expired, this workflow
   cannot perform the exact offline rebuild. It fails rather than silently
   reinstalling newer dependencies. Rebuilding years later would require
   retaining that validated wheelhouse as a release asset or in immutable
   external storage.

Start the workflow through **Actions → Rebuild Published DSL Release → Run
workflow**. Enter the stable tag and the matching source build run ID. Use the
workflow from a branch that contains P36; the job itself checks out the exact
published Suite tag, which must also contain P36.

## Verification steps

1. Download release assets directly from the specified tag and inspect the
   selected Actions run's status, repository and workflow identity.
2. Validate the stable lock, tag HEAD and P34 build attestation, including
   internal YAML/manifest hashes (P31).
3. Download the exact validated Python base artifact from the selected run.
   Compare **all** five Suite wheel SHA-256 digests, all selected external
   wheel SHA-256 digests, base environment report and wheel selection manifest
   against published P34 runtime provenance (P32–P34).
4. Checkout the five Python component repositories and two DSL source
   repositories by the **full SHAs** from the Suite lock (no floating refs).
5. Install the DSL compilers into a new, isolated runtime using the P33
   `--no-index` installer and the validated minimized wheelhouse.
6. Run P35 to verify installed package versions, pinned source checkout
   commits and regenerate all 32 YAML configurations. Compare reconstructed
   ZIP, runtime report and attestation **byte-for-byte** with the published
   release. Save rebuilt files as an Actions diagnostic artifact.

Every mismatch fails the CI job. The independent rebuild does not run market
simulations, retrain models, publish a GitHub release or mutate checked-in YAML.
A successful run demonstrates reproduction on the chosen CI runner from the
retained validated wheels; it is not a cryptographic producer signature.

## Limits

- P36 is deliberately an on-demand audit, not a job that recursively triggers
  new releases or incurs repeated expensive rebuilds.
- Github Actions may delete old run artifacts under retention rules. Such
  releases remain verifiable by P34 integrity checks but are not independently
  rebuildable via P36 without the original wheels.
- The actual end-to-end GitHub-hosted run must be verified on GitHub; local
  tests exercise contract fixtures, `python -I` and failure modes.
