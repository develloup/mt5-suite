# Python Build and Installation Order

First-party package dependencies determine build order. `tools/python_build_plan.py` reads the package metadata and builds a dependency graph, rather than relying on an alphabetical or hand-maintained package list. Required dependencies and enabled extras are considered when generating the build plan.

A dependency is installed before building its dependent package, using the same Suite release candidate version. The plan rejects cycles and unresolved internal requirements. The validation workflow builds the release distribution, installs it, creates an offline wheelhouse, and checks installation in a new runtime environment instead of relying on editable source installs.

The packages include Common, Models, Pipeline, Research and Orchestrator; the final ordering is derived from their current metadata. To inspect contracts locally, run:

```bash
python -I -m unittest discover -s tests -v
```

For release and artifact checks, see [Python distributions](python-packages.md) and [Releases](releases.md).
