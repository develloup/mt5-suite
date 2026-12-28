# Python API

Python applications can use the engine directly when a shell
subprocess is not appropriate. The public entry points are exported
from `mt5_trading_pipeline`.

## Load and compile a plan

Run the following in the [tutorial](workflow.md) project after
generating its YAML:

```python
from pathlib import Path
from mt5_trading_pipeline import (
    load_pipeline_definition,
    create_builtin_stage_registry,
    PipelinePlanCompiler,
)

definition = load_pipeline_definition(Path("generated/sample.yaml"))
registry = create_builtin_stage_registry()
plan = PipelinePlanCompiler(registry).compile(
    pipeline_id=definition.id,
    specs=definition.stages,
)
print(plan.graph.topological_order())
```

This loads and validates the runtime mapping and compiles the graph.
It does not invoke stage implementations.

## Execute with a project and build runtime

Continue with:

```python
from mt5_trading_pipeline import (
    ExecutionContext,
    ProjectContext,
    SequentialPipelineExecutor,
)
from mt5_trading_pipeline.build.defaults import create_default_build_runtime

project_root = Path.cwd()
build = create_default_build_runtime(
    definition_hashes=definition.definition_hashes,
    project_root=project_root,
    namespace=definition.id,
)
context = ExecutionContext(
    project=ProjectContext.create(project_root),
    build=build,
)
result = SequentialPipelineExecutor().execute(plan, context)
print(result.status.value)
for stage in result.stages:
    print(stage.stage_id, stage.status.value, stage.produced_artifacts)
```

Specify the project root yourself: this example intentionally uses
the current tutorial directory. The CLI's root resolution is not
automatically applied by this code.

## Compile PISL mappings in Python

```python
from pathlib import Path
from mt5_trading_pipeline.programs.compile_pisl import compile_source

files = compile_source(Path("demo.pisl"), validate_loader=True)
print(files["sample.yaml"]["stages"])
```

The helper creates the default factory catalog and loads explicit
module sources. It returns mappings rather than writing YAML/manifest
files. For provenance-aware output use the compiler CLI or the
appropriate Common serialization helpers.

For lower-level integration the DSL package offers
`PipelineSemanticAnalyzer` and `PipelineConfigurationGenerator`.
Common provides `parse`, `FunctionCatalog`, module loaders and
diagnostic structures. This separation allows source processing
without executing a pipeline.

## Convert explicit YAML to PISL

```python
from pathlib import Path
import yaml
from mt5_trading_pipeline.dsl import render_explicit_pipeline_dsl

mapping = yaml.safe_load(Path("generated/sample.yaml").read_text())
print(render_explicit_pipeline_dsl(mapping))
```

Validate and compare the regenerated mappings and definition hashes
before replacing an existing configuration workflow. The renderer
does not reconstruct a higher-level template structure.

## Extension points

The engine exposes stage specifications, artifact contracts,
factory context and a stage factory registry. Custom implementations
can be registered programmatically in a registry used by a plan
compiler. The stock CLI constructs its built-in registry; it does
not automatically discover an arbitrary custom stage from a YAML
or PISL declaration.

Prefer the standard units where possible, and test any new runtime
operation's input schema, output keys, failure propagation and cache
policy. The extension points are not a promise of compatibility
with unreleased internal classes.
