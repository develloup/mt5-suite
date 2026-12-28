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

The maintainer has specified v1.1.0 as the functional baseline for the first
handbook, including all tools in the supplied baseline (including Data
Manager and MarketStore). We prepare the handbook against this baseline
before publishing the planned v1.1.1 licensing/documentation patch release.
After the patch release is published, confirm that the handbook matches the
distributed artifacts and advance the documented release and site header to
that exact tag before deploying. The publication guard remains unchanged in
its requirement to match the latest published stable release.

1. Find the stable release using the GitHub Releases page or
   `gh api repos/develloup/mt5-suite/releases/latest`.
2. Verify its source lock, assets and installed component interfaces.
3. Review each handbook page: commands, defaults, supported features, links,
   screenshots and examples must correspond to this exact published release.
4. Remove the `<!-- release-review-required -->` marker and visible Draft notice
   from the reviewed pages. Do not remove them from unfinished pages.
5. Update `documentation/release-scope.md`: set the exact stable tag in
   `Documented release: **vX.Y.Z**`, update the descriptive scope text,
   set `project.site_name` in `zensical.toml` to `MarketForge Suite vX.Y.Z`,
   update version-specific download URLs and installation examples, and set
   `Review status: **Reviewed**` only after review is complete.
6. Run the local checks and build, then commit the reviewed handbook to main.
7. For the next release, repeat the review before marking the new tag as reviewed.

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
