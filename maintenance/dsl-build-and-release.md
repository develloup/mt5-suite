# DSL configuration build, provenance and publication boundary

## Public toolchain versus private configuration inputs

The PISL and ORSL compilers and execution tools are part of the public
toolchain; the author's existing concrete model, pipeline, orchestration
and research/query definitions are not. Generated configuration YAML,
trained artifacts, derived research output and any manifests/evidence
that reveal proprietary definitions must also be excluded from all public
release assets. Independently authored public samples may qualify under
their own reviewed publication scope.

**Current blocker:** the checked-in Suite manifest and workflows still
pin private configuration sources and require the generated configuration
archive for release assembly and historical rebuild verification. Build
Suite can finalize a complete RC as a public pre-release; the stable
workflow can publish the corresponding assets. Do not treat GitHub drafts,
RC labels, private checkout access or SHA-256 verification as permission
to distribute those generated artifacts.

This maintenance update documents the existing coupling without changing
it. A separate functional change is required before the next public release.
Review existing published assets independently. See
[third-party notices](../THIRD_PARTY_NOTICES.md) and [release lifecycle](releases.md).

## Existing integration

| Area | Current technical responsibility |
| --- | --- |
| Manifest / frozen lock | Pin DSL source revisions alongside runtime component revisions |
| Build Suite DSL job | Retrieve validated Python base output, compile/check DSL sources and stage results |
| `tools/minimize_dsl_wheelhouse.py` | Resolve the exact offline dependency closure from validated wheels |
| `tools/install_dsl_runtime.py` | Fresh offline compiler environment; verify versions, selection, wheel hashes and pip check |
| `tools/validate_dsl_release.py` / `tools/run_dsl_release.py` | Verify pinned checkouts, compiler parity and loader contracts, generate YAML |
| `tools/package_dsl_release.py` | Deterministic archive assembly and manifest integrity verification |
| `tools/release_assembly.py` and release controller | Verify required release cells, artifact identity and assembly before finalization/publication |
| `tools/rebuild_dsl_release.py` | Independently regenerate an authorized historical configuration archive and compare evidence |

The DSL compiler runtime uses the validated wheelhouse, offline equivalent
resolution and fresh installation with no package-index fallback. A missing
required wheel or mismatched distribution/hash fails validation. The runtime
report binds versions, wheel hashes and upstream validation evidence.

The compiler process produces declared YAML and manifests from the pinned
sources. Archive validation checks member paths and counts against its
manifest/contract, rejects duplicate or unsafe entries and verifies
recorded hashes. The attestation binds compiler/runtime/source/output
identities; the deterministic ZIP recipe checks ordering and timestamps.

This description intentionally does not list private definition names,
model IDs, private source paths or generated configuration contents.

## Required separation before further public release creation

A separate release implementation/qualification task must:

1. Remove private DSL inputs as a mandatory dependency of the public
   build/release recipe. Keep the PISL/ORSL compiler/runtime libraries and
   their normal tests in the public toolchain.
2. Run any needed private-definition compilation, parity and provenance
   in authorized internal infrastructure and store results outside public
   release assets. Treat public GitHub repository logs and evidence as
   visible; they must not contain confidential material.
3. Explicitly allowlist public outputs, including installers, Python/native
   packages, SDKs, license/source material, and only approved public
   fixtures. Review source locks, provenance, receipts, attestations,
   nested ZIPs and generated configuration evidence as well.
4. Adjust manifest, build plan, transport, release assembly, required-asset
   verification, promotion, recovery, cleanup and tests together. Never
   merely remove the ZIP upload while the public gate still requires or
   exposes private source/artifact identities.
5. Preserve separate historical verification contract where authorized.
   Qualify both complete public output and rejection of prohibited
   content, using synthetic fixtures.

The current [Build Suite](../.github/workflows/build-suite.yml) and
[Release Suite](../.github/workflows/release-suite.yml) are unchanged by this
documentation patch. Do not claim that they already implement the separation.

## Historical rebuild and evidence

[Rebuild Published DSL Release](../.github/workflows/rebuild-dsl-release.yml)
takes a stable release tag in the current workflow. It checks out that
release's recipe, downloads its immutable evidence, recovers the matching
validated compiler runtime and verifies the rebuilt outputs with the
original archive/report/attestation. The versioned DSL wheelhouse required
by the current rebuild path must actually exist for the selected release;
older releases may not have it. Never regenerate replacement evidence with
different wheels or source pins and label it as original.

Historical rebuilding is possible only with authorized access to the
original source/evidence and exact compiler runtime. Do not invoke a
public workflow for private source material or copy legacy configuration
outputs to a new public release. The historical verifier can be used
inside authorized private infrastructure; inspect the original tagged
recipe for its exact CLI and asset contract.

A successful reproducibility check is evidence of agreement with the
original inputs, not evidence that distribution is permitted.
