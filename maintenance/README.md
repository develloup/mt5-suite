# MarketForge Suite maintenance

This is the technical operating guide for the Suite integration repository.
It describes the current checked-in build, CI, packaging and release
contracts. It is not the stable user handbook or a patch history. The
customer-facing documentation in [documentation/](../documentation/index.md)
is versioned to the latest reviewed stable release and is published
separately through GitHub Pages.

The integration repository is public; these maintenance pages are also
visible on GitHub. Do not put credentials, private model or configuration
contents, production traces or unpublished release evidence here.

## Maintenance map

| Area | Guide | Main implementation |
| --- | --- | --- |
| Source locking and CI/CD | [Build and CI overview](ci-cd.md) | suite.json, tools/marketforge.py, GitHub Actions |
| Python | [Python builds and wheelhouses](python-build.md) | build-python.yml, validate_python_suite.py |
| Native C++ | [C++ builds and SDK staging](cpp-build.md) | build-cpp.yml, build_cpp_suite.py, sdk_release.py |
| Installers | [Distribution and packaging](distribution.md) | package_suite.py, packaging/ |
| RC and stable releases | [Release lifecycle](releases.md) | Build Suite, Approve RC, Release Suite |
| Qualification | [Verification and diagnostics](verification.md) | suite-preflight.yml, check_installation.py |
| DSL configuration publication boundary | [DSL build and provenance](dsl-build-and-release.md) | Existing DSL compile, archive and rebuild tooling |
| SDK package documentation | [Standalone SDK README](sdk.md) | Copied into the SDK archive by sdk_release.py |
| Public handbook | [Documentation maintenance](documentation.md) | zensical.toml, docs.yml, check_documentation.py |

## Operating principles

- Derive versions, paths, build settings and runner matrices from the
  checked-in manifest and immutable source lock. Do not hard-code a new
  release number into unrelated technical guides.
- Maintain independent component and package boundaries. A successful
  test or cache hit in one layer does not prove a later layer is valid.
- Rebuild or resume from the exact selected lock and verify every cell's
  identity and evidence before assembling a release.
- Keep installed application, developer workspace and test data isolated.
- Publish only whitelisted release assets and accompanying license evidence.
  Existing project-private model, pipeline, orchestration, research/query
  definitions and their derived artifacts are excluded by project policy.

**Current publication blocker:** the checked-in DSL release integration still
requires and publishes generated artifacts from private configuration inputs.
No new RC or stable publication to the public repository is authorized for
those materials. See the [DSL boundary](dsl-build-and-release.md) and
[third-party notices](../THIRD_PARTY_NOTICES.md). Updating this guide does
not change that workflow or grant permission to publish old private content.

## Local first checks

From the repository root with a supported interpreter for Suite tooling:

```bash
python -I tools/marketforge.py validate
python -I -m unittest discover -s tests -v
python tools/check_documentation.py
```

Expensive source builds, installer qualification and release publication
are separate operations. The checked-in manifests and workflows are the
authoritative implementation when examples and current configuration differ.
