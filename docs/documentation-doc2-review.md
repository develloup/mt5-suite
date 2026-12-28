# DOC2 review record (not published)

The public contents in the Introduction and Architecture chapters are written
as a conceptual user handbook. This record identifies source material for
reviewing them against the last stable release. It is not a release approval.

## Evidence available for this draft

The available Suite source snapshot declares `v1.1.0-rc29` in
`suite.json`. Component source snapshots and their public interface
documentation were supplied for the licensing review. The project maintainer
subsequently designated the complete supplied functional baseline as v1.1.0,
including Data Manager and MarketStore. Earlier editorial exclusions based
on legacy v1.2 labels are superseded by this decision. No feature is removed
from the handbook solely because of an older planning label. Final review
must still check the actual distributed assets and commands prior to publishing.

Only the public tooling source descriptions were used. No proprietary model,
pipeline, orchestration, query, trained artifact or research result was copied
into the handbook.

| Handbook area | Source material for release review |
| --- | --- |
| Suite and component overview | Suite `suite.json` and `README.md`; `docs/distribution.md` and `docs/python-build-order.md` |
| Data and research | Common Python, Common C++ and Research component READMEs and package metadata |
| Model, pipeline and orchestration roles | Models, Pipeline, Common Python and Orchestrator component READMEs |
| Simulation and plugin boundaries | Simulator, EA and Indicator component READMEs; Suite `docs/sdk.md` |
| Native inference | Inference component README and the released inference SDK/interface |
| Licensing and publication boundary | Project license policy, component notices, and the Suite third-party notices when present |

## Items for final verification

- DOC3 now documents installer names, managed runtime paths and Python versions
  directly from the supplied v1.1.0 baseline.
- Data Manager and MarketStore are included in the documented toolchain.
- Language grammar, compiler behaviour, backend artifact compatibility and ABI
  numbers require detailed review during the corresponding chapters.
- Check the release license notices at final publication. The handbook's
  baseline does not itself constitute a license change or a released artifact.

The new diagrams depict logical roles, not an exact released process or build
graph. Each expanded public page retains its DOC1 review marker. To approve
DOC2 for the latest stable release, check the actual packaged artifacts and interfaces, and remove page review
markers only after reviewing the content. The maintainer's v1.1.0 scope is
the editorial baseline, not a future development branch.
