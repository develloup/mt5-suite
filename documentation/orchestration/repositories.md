# Repositories and runtime roots

The orchestrator separates reusable definitions from environment-specific
data and outputs. You can create directories with the required structure
without publishing or cloning any private configuration repository.

## Model repository

```text
models-root/
  models/
    tutorial_set/
      modelset.yaml
      sample_short.yaml
      sample_long.yaml
    standalone.yaml
```

A modelset ID `tutorial_set` resolves to the directory under
`models/`, whose explicit `modelset.yaml` enumerates member files.
A standalone model is referenced by its filename (including the YAML
extension) relative to `models/`. The model resolver does not
automatically select all YAML files in a directory or append an extension
to an arbitrary model ID.

## Orchestration repository

```text
orchestrations-root/
  orchestrations/
    demo.yaml
    ea/
      review.yaml
  pipelines/
    ea/
      evaluation.yaml
  executions/
    local_ea.yaml
```

The repository must have `orchestrations/` and `executions/`.
`pipelines/` is needed for simulator workloads. Logical IDs
may contain subdirectories such as `ea/review`.

| ID or setting | Resolved file |
| --- | --- |
| Orchestration `demo` | `orchestrations/demo.yaml` |
| Orchestration `ea/review` | `orchestrations/ea/review.yaml` |
| Workload `ea/evaluation` | `pipelines/ea/evaluation.yaml` |
| Profile `local_ea` | `executions/local_ea.yaml` |

An explicit `-c /path/to/config.yaml` bypasses logical orchestration
ID lookup but the tool still needs an orchestration repository
for related definitions.

## Discovery

Use explicit roots in scripts and examples. Model discovery checks
the explicit root, then `MT5_MODELS_ROOT`, then ancestor and sibling
directories. Orchestration discovery checks the explicit root,
a repository discoverable from an explicit config path, the environment
root, and then the working-directory search.

The runtime implementation recognizes a sibling directory named
`mt5-orchestration` in its fallback search. Do not rely on that
implicit spelling when your checkout is called `mt5-orchestrations`;
pass its actual root explicitly.

| CLI override | Environment fallback |
| --- | --- |
| `--models-root` | `MT5_MODELS_ROOT` |
| `--orchestrations-root` | `MT5_ORCHESTRATIONS_ROOT` |
| `--project-root` | `MT5_PROJECT_ROOT`, then managed root |
| `--artifact-root` | `MT5_ARTIFACT_ROOT`, managed output or project artifacts |
| `--store-dir` | `MT5_STORE_DIR`, then `MT5_STORE` / managed root |

The managed layout uses the suite's root and output settings;
where configured, the orchestrator defaults its artifact root to
`<managed-output>/Orchestrations`. Otherwise the project root can
provide an `artifacts/` fallback. An artifact root must be resolved.

`--source` selects the MarketStore source and `--revision`
selects a revision for supported model stages. They are not
a global substitute for simulator profile configuration.

## Relative paths

There are several independent path bases:

- Modelset member paths are relative to the modelset directory.
- Logical orchestration and profile references are repository-relative IDs.
- The concrete pipeline uses its runtime project root.
- A bare EA artifact filename uses the EA root or
  `<project-root>/runtime/ea`; a relative EA path with directories
  is project-relative.
- Runtime outputs use the specified artifact root.

Keep long-lived definitions portable by separating writable output
locations and external stores from repository contents. Absolute
paths in resolved run manifests are local execution evidence, not
portable source definitions.

The public tool can run user-authored files; it does not grant
access to the project's private source configurations.
