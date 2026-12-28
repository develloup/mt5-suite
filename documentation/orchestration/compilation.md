# ORSL compilation and provenance

## Validate and generate

```bash
mt5-compile-orsl --help
mt5-compile-orsl validate experiment.orsl
mt5-compile-orsl compile experiment.orsl --output-dir generated
```

| Argument | Meaning |
| --- | --- |
| `validate` | Validate declarations, generated mappings and provenance without writing files |
| `compile` | Perform checks and write YAML plus manifest |
| `source` | .orsl entrypoint |
| `--module-root PATH` | Explicit dotted import root; repeatable |
| `--output-dir PATH` | Required for compile, forbidden for validate |
| `--skip-loader-validation` | Skip existing runtime loader checks; not recommended for execution-ready configurations |

Unlike PISL's optional loader validation, the ORSL CLI invokes
the backend loaders by default.

## Output naming

One top-level concrete declaration yields `<name>.yaml`.
For a source containing multiple declarations, the compiler adds
a kind-specific suffix:

| Declaration | Multi-export filename |
| --- | --- |
| `experiment demo` or `orchestration demo` | `demo.orchestration.yaml` |
| `pipeline workload` | `workload.pipeline.yaml` |
| `execution local_ea` | `local_ea.execution.yaml` |

The compiler also writes `dsl-manifest.json` in the output directory.
Use a fresh destination; existing output targets are not overwritten.
Collisions and unsafe filenames are rejected.

The name of a generated file is not necessarily the file path expected
by the runtime repository. For example, copy the multi-export profile
`local_ea.execution.yaml` into `executions/local_ea.yaml` under
your orchestration root. Keep the original generated bundle and
manifest for provenance.

## Modules

A dotted import refers to an explicitly resolved module source with
the .orsl extension. Use repeatable module roots when needed:

```bash
mt5-compile-orsl validate experiment.orsl --module-root modules
```

An unresolved, ambiguous or cyclic import fails. The compiler does
not probe arbitrary installed Python modules or execute imported
workloads. Only concrete declarations in the entrypoint are emitted.
ORSL is not a general templating or scripting engine.

## Compilation boundaries

    source and imports
           |
           v
    parser and shared types
           |
           v
    ORSL semantic analyzer
           |
           v
    YAML mapping generator
           |
           v
    existing loader checks
           |
           v
    YAML + DSL manifest

Even loader validation does not resolve all repository references,
expand the full run matrix, check EA binaries or inspect market data.
Run `mt5-orchestrate --dry-run` after installing the generated
definitions into the expected layout.

The writer does not launch a simulator or pipeline. Return codes
distinguish success, errors and invalid CLI usage.

## Traceability

The manifest records source module hashes and generated-output hashes.
It is not a signature, nor does it replace run IDs and recorded
runtime artifacts. Keep the original source bundle, generated files,
suite version, runtime data identity and execution logs together.
For changes, edit source and compile into a new destination rather
than modifying generated files silently.

The generic CLI is public. Repository-specific export scripts
and the project's private definitions are not prerequisites for
creating your own ORSL configuration.
