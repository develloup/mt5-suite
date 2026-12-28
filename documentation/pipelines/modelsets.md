# Modelsets

A modelset is a generated configuration that refers to concrete model
YAML files. It groups variants for the orchestrator; the PISL compiler
does not run, rank or combine predictions from these members.

## Group local instances

Append the following to the `variants.pisl` example in
[Reusable definitions](composition.md):

```text
modelset tutorial_set {
    schema_version: "1.0"
    kind: model_set
    members: [sample_short, sample_long]
}
```

Compile to a new directory:

```bash
mt5-compile-pisl compile variants.pisl --output-dir grouped --validate-loader
```

The two model configurations are accompanied by `modelset.yaml`:

```yaml
schema_version: '1.0'
kind: model_set
id: tutorial_set
members:
- id: sample_short
  model: sample_short.yaml
- id: sample_long
  model: sample_long.yaml
```

The shorthand refers to concrete local models, not parameterized
templates or arbitrary names. The modelset's ID defaults to its
declaration name.

## Explicit mappings

Alternatively, define member IDs and relative YAML paths explicitly:

```text
modelset tutorial_set {
    schema_version: "1.0"
    kind: model_set
    members: [
        {id: short, model: "sample_short.yaml"},
        {id: long, model: "sample_long.yaml"}
    ]
}
```

Member IDs must be unique. A relative model reference must point
to an appropriate YAML definition; validation of a path's syntax
is not a guarantee that its target exists or is executable.
Absolute paths, escaping paths and unsafe filenames are rejected.

Optional member fields include `role`, `weight` and `when`.
Top-level `runtime` metadata can describe the intended handling.
These settings remain orchestration configuration, not instructions
to the PISL compiler to execute a conditional stage, fit ensemble
weights or select a champion. Check the consuming orchestrator's
supported contracts.

## Generated filenames

| Bundle contents | Output |
| --- | --- |
| Concrete model `sample_short` | `sample_short.yaml` |
| One modelset | `modelset.yaml` |
| Multiple modelsets | `<name>.modelset.yaml` per set |
| Any successful compilation | `dsl-manifest.json` |

Filename collisions are errors. Keep the generated members and the
manifest together, preserving their relative paths.

Modelsets are part of the public *format*. The project's existing
private modelsets and pipeline definitions are not included in the
release. You must supply your own configurations.

Continue with [Orchestration](../orchestration/index.md) to coordinate
multiple runs.
