# Release lifecycle

## Version and source baseline

The maintained Suite manifest contains a candidate version such as
`vX.Y.Z-rcN`. A stable release is `vX.Y.Z` without the candidate suffix.
Select the next patch/minor/major series from the last published stable
tag or advance the existing RC cycle. Update the manifest deliberately;
do not infer the expected stable tag from a random source branch.

**Prepare Next Release** supports patch, minor, major or rc and defaults
to dry-run. The optional apply action creates a review PR; a maintainer
may also maintain the version in the manifest explicitly. Commit all
Suite changes before qualifying a candidate. Every changed source baseline
requires a new candidate instead of overwriting successful evidence.

See [next-release workflow](../.github/workflows/prepare-next-release.yml)
and `tools/next_release.py` for exact input contracts.

## Publication boundary — stop before dispatch

The current checked-in workflow still compiles and publishes legacy DSL
configuration assets generated from private inputs. The project policy
requires the exclusion of those contents and derived artifacts from
public RCs and stable releases. Do not start a build that can finalize a
public prerelease containing them. First implement and qualify the
separate release-content/transport change described in
[DSL build and provenance](dsl-build-and-release.md).

The workflow description below documents the existing mechanism, not
authorization to publish a particular payload. After the publication
blocker is resolved, requalify the adjusted contract and update this
guide. Check redistributed licenses, corresponding source availability
and private-content manifests before release approval.

## Release state and identity

| State | Meaning |
| --- | --- |
| New RC draft | Numeric release ID and candidate identity reserved; not published |
| Frozen baseline | Lock asset stored and verified against exact Suite commit/version |
| Partial draft | One or more verified successful cells, incomplete release |
| Qualified RC | All required cells, installers, verification and assembly evidence complete |
| RC pre-release | In the current implementation Build Suite finalizes a complete RC as a GitHub pre-release |
| Accepted RC | Manual approval creates immutable candidate and acceptance receipts |
| Stable draft | Separate stable publication identity derived from approved RC lock |
| Stable release | Verified complete stable draft published by Release Suite |

The checked-in Build Suite workflow finalizes a completed RC pre-release.
A GitHub pre-release is not private merely because it is a candidate.
If the desired future RC process is draft-only, that requires its own
workflow change; this document does not change RC visibility.

## 1. Build Suite

Run local contract tests first. The manual Build Suite workflow takes the
manifest path, optional `resume_release_id` and optional
`reuse_from_release_id`.

- **New candidate:** omit the resume ID. The draft job freezes the selected
  source baseline before the matrix begins.
- **Resume:** use the exact incomplete managed draft's numeric ID, with
  unchanged candidate version, Suite commit and frozen lock. Recovered
  cells must pass validation. A published RC is not a mutable draft.
- **Reuse:** the explicitly selected older RC can supply compatible
  verified third-party Python wheel candidates and the matching npm graph.
  It is not approval to reuse first-party build outputs or skip current
  qualification.

The current workflow validates Suite contracts on both target platforms,
checks storage API availability, runs Python/native and downstream jobs,
and assembles lock-bound release evidence. Required assets/cells must be
complete before finalization. A storage preflight does not prove a
billing quota or external service availability.

The exact Suite release ID, lock SHA-256, component identities and cell
reports are propagated through the build. Do not delete/replace conflicting
assets or copy from another draft to make a run appear successful. Resume
only through the supported identity verification path.

## 2. Accept an exact RC

After the hosted qualification and independent manual installer/GUI
checks pass, run [Approve RC](../.github/workflows/approve-rc.yml)
on the default branch with:

| Input | Value |
| --- | --- |
| release_id | Numeric release ID of the published complete RC |
| evidence_digest | Exact SHA-256 of marketforge-suite-evidence.zip, with sha256: prefix |
| accepted | True only after manual installation and GUI acceptance |

The configured commit and candidate must match the accepted release.
The workflow validates the tag, frozen lock, expected asset inventory and
evidence. It records the candidate and a create-only approval receipt under
`marketforge-candidates`. Retrying identical approval is safe; a changed
receipt is not an edit of the accepted release. Do not advance the Suite
commit between building and approving this RC.

The old `record_candidate` and `approved_run_id` dispatch inputs are no
longer the manual qualification mechanism. Approval is separate.

## 3. Stable promotion

[Release Suite](../.github/workflows/release-suite.yml) requires the approved
candidate baseline and the configured release credentials. It derives the
stable recipe from the pinned candidate, prepares a separate stable draft,
invokes Build Suite with stable identity, validates all rebuilt assets
and publishes only the fully verified stable draft.

The promoted stable lock preserves the pinned source/dependency contracts;
stable first-party versions are stamped appropriately. An RC binary is not
converted into a stable build merely by renaming it. Stable publication
must not invoke the RC pre-release finalizer.

If publication was interrupted after qualification, the existing draft
publication path requires all three inputs
`resume_stable_release_id`, `resume_stable_lock_digest` and
`resume_stable_evidence_digest`. This is a publication-only path for an
already qualified stable draft, not a way to bypass missing build tests.

The `cleanup_rc_drafts` option permits cleanup of managed untagged RC
drafts for the cycle only after verified stable publication. Review
retained evidence and intended IDs. Never delete unrelated releases or
assume a partially cleaned stable draft can be reconstructed by renaming
assets. A verified already-published release can retry the supported
cleanup path.

## Release evidence and publication checks

The lock, asset digests, materialized dependency provenance, complete cell
evidence, installer qualification and approval bind the exact release.
Published content must also be manually reviewed against the current
license and private-content policy. Integrity checks prove contents
match recorded hashes; they do not prove that the contents are permitted
to be distributed.

Use [verification](verification.md) for acceptance and diagnostic checks.
Once the stable distribution is accepted, review the user handbook against
that release and deploy via [documentation maintenance](documentation.md).

### Draft failure diagnostics

Failed release build cells upload `diagnostics-<cell>-<run-id>-<run-attempt>.zip`
using the existing draft ReleaseArtifactStore, not Actions artifact storage.
Only top-level diagnostic reports are collected; packaging, installation and
assembly command output is captured separately. A failed upload does not mask
or replace the original job failure. No archive is uploaded if no report exists.
Diagnostics are excluded from draft evidence and resume asset allowlists, never
used as qualified build inputs, and deleted before RC or stable publication.
Published asset checks remain strict. Failed drafts retain reports until asset
or draft deletion (including configured stable-release draft cleanup). Reports
may contain internal paths and must not be published. Standalone builds without
an identified draft retain workflow console output only.
