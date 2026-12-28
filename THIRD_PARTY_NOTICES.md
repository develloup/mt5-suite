# Third-party notices

This is a source-level inventory, not a complete binary distribution SBOM.
Dependencies and their transitive components retain their own licenses.
Preserve the exact notices and license texts shipped with the resolved
versions when redistributing their binaries, and satisfy any additional
source or relinking obligations. This repository's license does not grant
rights to third-party market data, models, or trademarks.

## Project-owned code and separate release artifacts

The GPL-3.0-or-later license in LICENSE applies to project-owned build/release tooling,
tests and documentation, not the Data Manager artwork or other third-party
content. It does not license files fetched from other repositories or the
software, data and configurations inside release archives.

| Item | License / status | Source |
|---|---|---|
| Data Manager ICO (`packaging/windows/marketforge-data-manager.ico`) | Adapted artwork; SVG Repo License | https://www.svgrepo.com/svg/474765/candle-sticks/ |
| Data Manager SVG used to generate ICO | See mt5-trading-common-py's notices | `tools/generate_data_manager_ico.py` |
| Node.js | MIT plus upstream third-party terms | https://github.com/nodejs/node/blob/main/LICENSE |
| dukascopy-node | MIT plus package notices; verify locked version | https://github.com/Leo4815162342/dukascopy-node/blob/master/LICENSE |
| Qt 6 | LGPL-3.0/GPL or commercial, depending on module | https://www.qt.io/development/open-source-lgpl-obligations |
| PyQt6 | GPL-3.0 or commercial, not LGPL | https://www.riverbankcomputing.com/software |
| NSIS | zlib/libpng and component-specific terms | https://nsis.sourceforge.io/License |
| vcpkg | MIT; individual ports retain own licenses | https://github.com/microsoft/vcpkg/blob/master/LICENSE.txt |

The Suite already collects some dependency notices (native runtime, Qt and
the private Node/npm package inventory). This is not a complete license or
corresponding-source distribution mechanism.

## Publication boundary (release review required)

The current DSL release job compiles private mt5-models and mt5-orchestrations
inputs to YAML and publishes the versioned DSL configurations archive. See
`maintenance/dsl-build-and-release.md` and `.github/workflows/build-suite.yml`.
Keeping those repositories private does not keep the resulting downloadable
configurations private. Release assets, lock/provenance manifests, test
fixtures, installers and all additional archives must be reviewed before
public distribution. Existing concrete private definitions and derived artifacts must be
excluded from every published Suite version; use separate authorized
internal storage for private build outputs.
Review existing published assets as well. This license patch does not change
the workflow, archive contents, packaging, version or release behavior and
does not authorize public publication of confidential material.

## Previously granted licenses

The standard license for new project-owned toolchain code is
`GPL-3.0-or-later`. The MIT text retained in `LICENSES/MIT.txt` records the
previous project licensing. Any rights already validly granted on earlier
versions remain in effect; this change does not revoke them and does not
grant a new MIT license for GPL-only contributions. Original third-party
licenses, notices and copyright attributions remain unchanged.

## Public release boundary

Existing concrete trading and research content is confidential and remains
outside the GPL grant: model definitions and weights, concrete pipeline
definitions, orchestration/execution configurations, research queries and
studies, strategy parameters, and their derived artifacts and results.
This includes compiled PISL/ORSL YAML, private MRQL configurations, and
any other output that exposes these definitions.

None of this existing private content may be included in a published Suite
version. This is the intended release policy, not a verification of existing
public artifacts or a change to the release workflow.
Public releases must contain the reusable tools and, if needed, separately
authored and explicitly approved public examples only. Do not copy
private content into source archives, binaries, installers, wheels,
release assets, provenance manifests or logs. Private validation and
authorized internal storage remain separate from publishing a version.
The GPL does not automatically license independent inputs or outputs,
but any material that actually incorporates GPL-covered code must
satisfy its applicable license when distributed.
