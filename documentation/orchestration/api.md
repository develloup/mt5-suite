# Python API

Applications can integrate the orchestration engine directly instead
of spawning the orchestration CLI. The stock CLI adds discovery,
settings overrides, orchestration-specific reporting and simulator
workload handling.

## Inspect experiment expansion

```python
from mt5_trading_orchestrator.config.orchestration_config import ExperimentSettings
from mt5_trading_orchestrator.experiments.windows import expand_experiment

settings = ExperimentSettings(
    type="walk_forward",
    range_from="2024-01-01",
    range_until="2024-12-31",
    train_months=(4, 6),
    validation_months=1,
    test_months=1,
    step_months=2,
)
for window in expand_experiment(settings):
    print(window.train_months, window.fold_index,
          window.train, window.validation, window.test)
```

This example returns seven windows without reading data or
executing any pipeline.

## Resolve a pipeline definition

Run inside the first orchestration's tutorial workspace:

```python
from pathlib import Path
import yaml
from mt5_trading_orchestrator import RunContext, resolve_pipeline_definition

path = Path("models-root/models/tutorial_set/sample_short.yaml")
definition = yaml.safe_load(path.read_text(encoding="utf-8"))
context = RunContext(
    symbol="TESTFX",
    timeframe="M1",
    train_periods=("2025-01-01..2025-06-30",),
    validation_periods=("2025-07-01..2025-08-31",),
    test_periods=("2025-09-01..2025-12-31",),
)
resolved = resolve_pipeline_definition(
    definition, context, project_root=str(Path.cwd())
)
print(yaml.safe_dump(resolved, sort_keys=False))
```

This is pure configuration resolution. It does not execute
the resulting YAML or prove that its inputs exist.

## Prepare and execute a group

```python
from pathlib import Path
from mt5_trading_orchestrator import Orchestrator, OrchestratorConfig, RunContext

root = Path.cwd()
artifacts = root / "api-artifacts"
engine = Orchestrator(
    OrchestratorConfig(
        jobs=1,
        pipeline_command="mt5-run-pipeline",
        run_root=artifacts / "orchestrator" / "runs",
        artifact_root=artifacts,
        project_root=str(root),
        dry_run=True,
    )
)
context = RunContext(
    symbol="TESTFX",
    timeframe="M1",
    train_periods=("2025",),
)
prepared = engine.prepare_runs(
    root / "models-root" / "models" / "tutorial_set",
    (context,),
)
for result in engine.execute(prepared):
    print(result.model_id, result.status, result.run_dir)
```

This prepares two dry-run member results and writes plan files.
For real execution, set `dry_run=False` after checking data,
definitions and the worker command. The direct API does not
automatically implement every CLI-level guard; for example, apply
your own matrix cap before invoking execution.

## Compile ORSL in Python

```python
from pathlib import Path
from mt5_trading_orchestrator.programs.compile_orsl import compile_source

files = compile_source(Path("experiment.orsl"))
print(files["demo.yaml"])
```

The helper loads and validates the source and returns generated
mappings. Use the CLI for provenance-aware file output.

The lower-level ORSL backend provides
`OrchestratorSemanticAnalyzer` and
`OrchestratorConfigurationGenerator`. Common's DSL frontend
provides parsing, typed analysis and module resolution.

Simulator preparation and execution helpers live in
`mt5_trading_orchestrator.execution.simulator`. They accept
explicit execution profile paths and contexts, and expose
command/result records. Prefer these helpers or the documented CLI
to reproducing environment-dependent native command construction.

The API examples refer to v1.1.0 and are not an ABI guarantee
for unrelated internal classes.
