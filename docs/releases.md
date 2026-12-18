# MarketForge Suite Release Lifecycle

`suite.json` is the maintained source for Suite version, component repositories, build profiles, runner settings and optional verification parameters. The Suite controller resolves symbolic refs into immutable commit SHAs and writes a lock shared by Python, C++, DSL and distribution jobs.

## Release candidates

For the next cycle, see [v1.1.0 release preparation](v1.1.0-release-plan.md).

Use **Prepare Next Release** on the default branch to compute the next candidate
from the latest published stable Suite release (numeric version ordering, not
publication date). The workflow checks the stable tag and its immutable Suite
promotion receipt and manifest. It never uses an unpublished RC as a stable
base. A malformed or missing receipt is an error, not a reason to fall back
silently to an older release.

| Increment | Example (latest stable v1.0.0) |
| --- | --- |
| patch | v1.0.1-rc1 |
| minor | v1.1.0-rc1 |
| major | v2.0.0-rc1 |
| rc | v1.1.0-rc1 → v1.1.0-rc2 |

The default is a dry run. Enable `apply` to create a manifest-only pull request
on a new preparation branch; merge it before running **Build Suite** manually.
The repository must permit GitHub Actions to create pull requests. The job
does not publish a release or create a candidate lock. An existing preparation
branch is not overwritten; review the associated branch/PR first. If PR creation
fails after the push, open the PR from the existing preparation branch manually.

An open cycle cannot be replaced with a different cycle or reset to RC1.
Preparing the same unchanged RC1 is a no-op (including the already prepared
v1.1.0-rc1). Use `rc` to advance an open cycle, also after a failed build.
Existing release tags, draft releases and recorded target RCs are rejected.
The latest stable release is also set as `verification.upgrade_from`.

Local equivalent (requires authenticated GitHub CLI access to the Suite):

```bash
python -I tools/next_release.py --repository OWNER/mt5-suite --bump minor
python -I tools/next_release.py --repository OWNER/mt5-suite --bump minor --write
```

`--base v1.0.0` optionally asserts the expected published stable version; it
cannot override release history. The local tool changes only the maintained
manifest with `--write`; commit it before Build Suite. Version preparation
uses the standard Suite release recipe (`suite.json` in the published tag),
not an arbitrary historical maintenance branch.

Use the prepared candidate version, commit manifest and tooling changes,
then run **Build Suite** manually. Local contract tests run before expensive CI jobs. The build verifies checkout SHAs, produces Python/native/installer/DSL assets and collects results only when all required matrix cells report the same lock and Suite version.

With **record_candidate=false** (default), Build Suite qualifies and retains artifacts without recording the baseline. Enable **record_candidate=true** explicitly after trial qualification and visual acceptance, and supply the successful trial run ID as `approved_run_id`. Successful candidate metadata is recorded under the `marketforge-candidates` branch. Candidate artifacts in GitHub Actions have a finite retention period; the metadata alone cannot recover expired validated wheelhouse bytes. Candidate content changes require a new candidate baseline rather than overwriting a successful one.

## Stable promotion

Run **Release Suite** for a successful candidate baseline. The controller reconstructs the stable version without the prerelease suffix, validates source/lock/tooling identity, rebuilds and verifies deliverables, and stages the GitHub Release assets. The approved Suite version is injected into Python distribution metadata and native binaries; native ABI versions and CMake package compatibility numbers remain separate contracts.

The stable release includes installable Python packages, Linux/Windows native deliverables, installer assets, checksums and the versioned DSL configuration ZIP plus its Python runtime provenance and build attestation. The release controller verifies these files before publication. Stable publication is a separate, manual action; ordinary build workflows do not publish stable releases.

## Credentials and repository access

The Suite uses `SUITE_READ_TOKEN` to access private component repositories. Release publishing uses the configured GitHub token/permissions and the repository-specific release credential. Keep secrets in GitHub Actions rather than source or manifests. `suite.json` pins source repositories, including `mt5-models` and `mt5-orchestrations` for the DSL build.

## Local checks

```bash
python -I tools/marketforge.py validate
python -I -m unittest discover -s tests -v
```

For a local locked build, use `tools/marketforge.py freeze` followed by the appropriate `prepare` and validation commands. See [Python distributions](python-packages.md), [C++ CI](cpp-build.md), [DSL configuration build](dsl-build-and-release.md), and [Installers](distribution.md).

## Rebuilding a published DSL release

The independent rebuild verifies a published DSL ZIP against the pinned Suite lock and matching compiler/runtime provenance. Use [DSL rebuild verification](dsl-rebuild-verification.md). It requires the original validated wheels, retained or archived separately from the stable release.

### RC artifact transport (P12 foundation)

`tools/artifact_store.py` introduces a file-oriented transport for genuine RC
release assets. It is not yet wired into CI: the existing Actions transport and
P11 retention/cleanup remain unchanged. The next migration must coordinate
release creation and finalization in a single workflow, serialize competing
writers, and keep incomplete releases as drafts. Do not use releases as a general
purpose CI cache; confirm the applicable GitHub terms before migrating temporary
intermediate data.

The CLI uses `GH_TOKEN` with repository contents write permission for creation
and upload, and read permission for retrieval. Pass the exact Suite commit and
RC version on every invocation. Creation returns the numeric release ID; use
that ID rather than resolving a tag in subsequent jobs. Example (a real RC only):

```sh
python tools/artifact_store.py --repository owner/repo --version v1.1.0-rc1 \
  --commit "$SUITE_COMMIT" create
python tools/artifact_store.py --repository owner/repo --version v1.1.0-rc1 \
  --commit "$SUITE_COMMIT" --release-id "$RELEASE_ID" put installer.zip installer.zip
python tools/artifact_store.py --repository owner/repo --version v1.1.0-rc1 \
  --commit "$SUITE_COMMIT" --release-id "$RELEASE_ID" get installer.zip installer.zip \
  --digest "$EXPECTED_DIGEST"
```

Only drafts marked as belonging to the exact Suite commit accept writes. Existing
assets with identical size and SHA-256 are accepted without another upload;
conflicting assets are rejected, not overwritten. Downloads are verified before
atomic replacement. The expected digest must come from trusted build metadata.
Files must be nonempty and smaller than 2 GiB. GitHub must report the asset SHA-256;
missing digests fail closed. No publish, delete, resume or promotion operation is
provided yet. The workflow migration must also preserve the identity marker in
the release body, and must verify the complete expected asset set before removing
the draft flag. Hosted API integration remains to be tested.

### P13a: draft preparation during storage migration

Build Suite defaults to `github-actions`. The manual `artifact_backend` choice
`github-release` initially ran **draft preparation only** (see P13c below):
no compilation, candidate approval or publication takes place. It requires the
default branch, an RC manifest and `record_candidate=false`. Only the draft job
receives additional contents-write permission. Reusable promotion builds retain
the existing Actions backend. Existing releases are never replaced automatically;
leave this option unused for normal builds until the migration is complete.

### RC directory bundles (P13b)

`python tools/artifact_bundle.py` accepts the same explicit repository, version,
commit and release ID as the file transport. `put-directory NAME SOURCE` packs
one directory (including hidden files) into a ZIP and uploads it. `get-directory
NAME DESTINATION --digest SHA256` verifies the archive before extraction into a
new directory. Symlinks are not supported. `get-pattern PATTERN DESTINATION
--index INDEX.json` downloads matching files from a trusted JSON mapping of asset
names to `sha256:...` digests; no match is an error. Pattern downloads are atomic
per file, not as a group. Existing workflow behavior is unchanged.

### Draft baseline (P13c)

The manual `github-release` path now freezes the baseline using the existing
prepare-suite action and stores `.marketforge/lock.json` as the release asset
`marketforge-suite-lock.json`. The draft job exposes its release ID, version,
Suite commit and asset SHA-256 digest. The asset digest is distinct from the
canonical lock digest. `tools/release_lock.py get --digest SHA256` restores a
verified lock using `MF_RELEASE_ID`, `MF_VERSION`, `MF_COMMIT`, `GH_TOKEN` and
`GITHUB_REPOSITORY`. Both directions validate the lock identity. Compilation
and publication remain disabled for this backend until subsequent patches.
An existing draft still requires explicit recovery; automatic resume is not
implemented. The default Actions backend remains unchanged.

P13d connects the Python matrix to the draft backend. Both the planning job
and each matrix cell retrieve the pinned release lock. Successful cells upload
selected validation outputs as `marketforge-python-<os>-<python>-<profile>.zip`.
Failed cells leave the draft incomplete; diagnostics remain in job logs.
The legacy Actions path is unchanged. The draft path is not a full suite build
until the remaining consumers and finalization are migrated.

### Native draft transport (P13e)

The draft controller calls the existing native build workflow with the release
identity and pinned baseline digest. Both native OS cells fetch that baseline
and upload successful native reports and packages as `marketforge-cpp-<os>.zip`.
The archive preserves workspace-relative paths, including `cpp-validation/`.
The existing native build and inference-family checks remain unchanged.
Failed builds remain in the job logs; the draft is not finalized. The legacy
Actions transport remains the default. Downstream release consumers are not
migrated yet. The release asset size limit applies to each OS bundle.

### Draft finalization (P13h)

The manual release-backed build publishes a pre-release only after all build,
packaging, verification and assembly jobs succeed. The final job checks the
exact asset inventory, the workflow-pinned lock and evidence digests, the
assembly summary and the evidence checksum inventory before removing draft
status. It does not record manual approval or promote a stable release.
The Actions backend remains the default until integration is complete.

### Draft recovery (P14)

Supply `resume_release_id` to Build Suite with `artifact_backend: github-release`
for an incomplete draft at the same RC version and exact Suite commit. The frozen
lock is restored and verified; unexpected assets or assets without a lock are
rejected. Python, native, DSL, installer and verification cells independently
validate provenance, environment and dependency digests before reuse. Only absent
cells are built. A partial DSL pair or conflicting asset fails closed; no assets
are deleted or replaced. Existing assembly evidence is validated against the
complete current asset inventory and reused without repacking. Finalization
rechecks the evidence and inventory before publishing. Published RCs cannot be
resumed. Runner updates may prevent reuse; system SDK contents are not fully
fingerprinted. The Actions backend is unchanged.

### Approve a published RC without rebuilding

After a successful GitHub Release backend build, manually test the installers
and GUI. Run **Approve RC** on the default branch at the same Suite commit,
using `suite.json`, the published release ID and the SHA-256 digest (including
`sha256:`) of the accepted `marketforge-suite-evidence.zip`. Check `accepted`
only after manual acceptance. The workflow verifies the tag, frozen lock,
asset index and evidence, then records the existing candidate baseline. It
neither uploads Actions artifacts nor changes the pre-release. The legacy
Actions-backed approval path remains available. Do not advance the Suite
commit between building and approving this RC.

Published RC approval additionally records a create-only receipt at
`approvals/<rc-version>.json` on `marketforge-candidates`. It pins the release ID,
Suite commit, candidate digest and the lock and evidence asset digests. Retrying
approval with identical evidence is safe; a different receipt is rejected.
The receipt survives RC release deletion. This step does not delete releases
or change the stable build transport.

### Stable build storage (foundation)

Stable build drafts use a separate storage identity, with `prerelease=false`.
Only the explicit `create_stable` API can create these drafts; the RC creation
and finalization paths cannot publish a stable build. Existing assets remain
immutable. The stable workflow continues to use Actions artifacts until the
promotion lock transfer and stable publication integration are completed.

### Stable draft build backend (P16b2)

Release Suite accepts `artifact_backend=github-release` to create a stable draft
and transfer the pinned promotion lock directly to Build Suite. The build jobs
use the same release asset transport as RCs. Stable assembly checks the promoted
Python dependency inventory. This path stops at validated draft evidence; it
must not invoke RC finalization or the legacy publication jobs. The default
remains `github-actions` until stable publication is integrated. Do not start a
production stable draft until that integration is available. Existing stable
drafts are not automatically reused by the preparation step.

### Storage preflight and first hosted qualification

Build Suite checks the selected storage API before preparing its baseline.
Release Suite also checks storage before creating the promotion recipe. These
checks are read-only: an accessible Actions artifact API does not prove that
billing quota is available. The release backend does not probe Actions uploads.
Use `github-release`, `record_candidate=false` and an empty resume ID for a new
RC. Keep the Suite commit unchanged for resume and approval. Run Approve RC only
after manual installer acceptance; then select `github-release` in Release Suite.
A rerun of Release Suite for an already verified stable release retries managed
RC cleanup without rebuilding. An interruption during stable draft asset removal
still requires manual recovery; do not delete the draft or RC evidence blindly.

### P18: Release-only transport

Build Suite and Release Suite now use Release assets exclusively. The old
backend selector, trial-run approval inputs and Actions-artifact jobs are
removed. Use Approve RC for manual acceptance. Standalone Python and C++ builds
transfer only their frozen recipe via job outputs; binaries are not retained.
Diagnostics remain in job logs. Native Actions caches are unchanged.

New stable releases retain a versioned DSL wheelhouse ZIP, verified against the
published runtime provenance and included in the release asset manifest.
Rebuild Published DSL Release takes only the stable tag. Older releases without
this asset cannot use the new offline rebuild path; they are not modified.
Historical Actions-artifact helper scripts are not invoked by workflows.
