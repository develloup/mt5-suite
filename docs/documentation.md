# Maintaining the public handbook

The English handbook lives in `documentation/`. Zensical builds only that
directory. The existing `docs/` directory is internal technical source material,
not an automatic input to GitHub Pages.

## Local preview

Linux:

```bash
python3.12 -m venv .venv-docs
source .venv-docs/bin/activate
python -m pip install -r requirements-docs.txt
python tools/check_documentation.py
zensical serve
```

Windows (PowerShell):

```powershell
py -3.12 -m venv .venv-docs
.\.venv-docs\Scripts\Activate.ps1
python -m pip install -r requirements-docs.txt
python tools/check_documentation.py
zensical serve
```

Open http://localhost:8000. Build using `zensical build --clean --strict`.
Generated files in `documentation-site/` are ignored by Git.

## Review and release binding

The public site documents the **latest published stable GitHub Release**.
Do not derive the documented version from the development manifest
(`suite.json`), a release candidate or the branch name.

The first complete handbook describes the supplied v1.1.0 functional
baseline. DOC15 completes the user-facing pages and removes their drafting
notices. The central scope remains **Draft** until the published distribution
has been checked. A completed page is not evidence that an actual installer
or SDK archive has passed acceptance.

The planned v1.1.1 licensing/documentation patch release is a separate
release operation. Do not edit the handbook's version to v1.1.1 before
confirming that its released feature set and assets match the handbook.

### Release-wide acceptance checklist

1. Identify the latest published stable release using
   `gh api repos/develloup/mt5-suite/releases/latest`. Confirm its exact
   tag, published state, source lock and actual assets.
2. Compare the published component inventory, notices, installers, SDK
   archives, supported interpreter/profile inventory and installed paths
   with the handbook. Confirm that existing private models, pipelines,
   orchestrations, queries and their generated artifacts are not in the
   public distribution.
3. Verify installation on the released platforms. Check version, workspace
   diagnostics, GUI probes, Python environment, native inference library
   identity and the applicable SDK/module-loading checks. Perform small
   end-to-end exercises using the public examples, without requiring any
   private content. Record which platform/backend checks were not run.
4. Review the domains in the handbook against the published contracts,
   comparing CLI help, supported language capabilities, schema/ABI and
   actual file formats. Any correction requiring further review carries
   the page marker `<!-- release-review-required -->` and the visible
   Draft notice until resolved.
5. For a different stable release update the exact tag in
   `documentation/release-scope.md`, the site title in `zensical.toml`,
   release overview/notes and navigation, version-specific download URLs,
   filenames, program installation paths and shell examples. Audit all
   occurrences of the previous release number, including unprefixed
   filenames. Historical material may retain historical version references;
   do not blindly replace schema, ABI, Python, compiler or runtime versions.
6. Only after the content and distribution checks are complete set
   `Review status: **Reviewed**` and replace the pending-review paragraph
   in `release-scope.md` with the verified distribution scope. Remove any
   remaining page review notices once their checks pass.
7. Run the local checks, documentation tests and strict site build. Review
   the rendered site, including navigation, internal section links, code
   blocks, diagrams, tables, search and mobile layout. Confirm that only
   the intended documentation assets are in the build output.
8. Commit the reviewed handbook to main and deploy only when the release
   gate accepts the exact GitHub latest stable tag.

For the v1.1.1 patch release, repeat step 5 after verifying the actual
artifacts. A change to the visible handbook tag is not a request to change
the Suite manifest, component tags, installer code or application source in
a documentation patch.

Verify the release gate locally:

```bash
gh api repos/develloup/mt5-suite/releases/latest > /tmp/mt5-docs-latest.json
python tools/check_documentation.py --latest-release-json /tmp/mt5-docs-latest.json
```

Drafts are intentionally buildable locally and on CI, but not deployable.
Keep documentation updates in a dedicated branch until ready; main can contain
software development changes because the site consumes only its reviewed
documentation directory. The automated gate checks the release identity and
review markers, not the factual accuracy of the content.

## GitHub Pages

In the Suite repository, go to **Settings → Pages → Build and deployment**.
Choose **GitHub Actions** as the source. If configuring deployment protection,
allow only the main branch for the `github-pages` environment.

Pushes and pull requests touching documentation build and validate the site
without publication. Publishing is deliberate:

```bash
gh workflow run docs.yml --ref main -f publish=true
```

The workflow compares the reviewed tag to the GitHub latest stable Release
API and checks again immediately before deployment. It uploads a Pages
artifact only for a valid manual publication. Existing public Pages content
remains unchanged until a successful deployment. If a new stable release is
published, review and deploy its documentation promptly; a previous site does
not automatically change its version or content.

The expected project URL is https://develloup.github.io/mt5-suite/.
No separate gh-pages branch is necessary. A Pages artifact is required by
the official deployment workflow; the Suite release build and its transport
remain unaffected.

## Public content boundary

Only author new neutral examples for public use. Never copy or include
existing proprietary models, concrete pipelines, orchestration definitions,
research queries, their generated artifacts or internal results. Verify the
redistribution rights of all data, screenshots and third-party material.
The documentation workflow must not fetch private dependencies or use
SUITE_READ_TOKEN. Existing technical pages can be adapted only after review
against the release and the publication boundary.

Organize docs by user tasks. Per-tool guides should cover purpose, use cases,
requirements, quick start, concepts, configuration, input/output, examples,
limitations, troubleshooting and reference. Keep patch histories out of the
user handbook; release notes describe user-visible stable changes.
