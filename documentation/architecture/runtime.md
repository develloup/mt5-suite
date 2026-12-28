# Runtime and workspace boundaries

<!-- release-review-required -->

> **Draft:** Review against the latest published stable release before publication.

## Program files and user files

Treat the installation and the workspace as separate concerns. An installed
program or SDK contains executable code and interface definitions; a workspace
contains the data and inputs you use with that code, plus the results produced
by your runs.

A conceptual directory layout might look like the following. It is not a
literal installation path or a promise of the names used by every release.

```text
Workspace
  Source data        # Provider downloads and imports
  Market data        # Prepared store
  Configuration      # Instrument, calendar and tool settings
  Models             # User-supplied definitions and artifacts
  Experts            # User-developed EA modules
  Indicators         # User-developed indicator modules
  Libraries          # Compatible native dependencies
  Results            # Research, processing and simulation outputs
```

Use [workspace setup](../getting-started/workspace.md) and the
[configuration reference](../reference/configuration.md) for the actual
released path settings and their precedence. Never assume that an environment
variable from a development checkout selects the intended installed runtime.

## Native host and plugins

```mermaid
flowchart TD
    User["User or automation"] --> CLI["Simulator CLI"]
    User --> GUI["Simulator GUI"]
    CLI --> Host["Simulator runtime"]
    GUI --> Host
    Host --> Access["Native market-data access"]
    Access --> Store["Prepared store"]
    Host --> EA["EA module"]
    Host --> Indicator["Indicator module"]
    EA -. optional .-> Native["Inference runtime"]
    Native --> Model["Compatible model artifact"]
    Host --> Results["Run results"]
```

The CLI and GUI represent different ways to interact with the simulation
runtime. A plugin runs within the supported host interface; it is not
necessarily an executable that can be launched directly. The host normally
controls its lifecycle and available callbacks.

An EA must be built with a compatible SDK and binary interface. An indicator
must match the host's indicator/module conventions. Native inference is an
optional integration, subject to the backend and model artifact supported
by the installed version.

## Python and native execution

Python data and model preparation produce artifacts that native components can
consume when the corresponding format and interface are compatible. That
exchange does not inherently require the native simulator itself to execute
inside the Python interpreter.

Conversely, using the native simulator does not install or activate the
Python research and training environment. Follow the published installation
procedure for the component needed by your workflow.

## Protect your workspace

- Keep original source data or a documented way to recover it.
- Rebuild or migrate prepared storage only after checking the released format
  compatibility and migration guidance.
- Keep results and model artifacts associated with the run that produced them.
- Preserve user files when replacing program files or upgrading an SDK.
- Do not mix native binaries from incompatible releases or model backends.

Actual install, update and removal procedures are covered by
[Getting Started](../getting-started/index.md).
