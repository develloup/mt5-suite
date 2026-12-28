# Pipeline and orchestration commands

PISL defines stage composition; ORSL coordinates workloads, experiments and execution. Both compile to generated configuration consumed by existing runners. Use validation or dry-run modes where provided before executing an expensive process. See the [pipeline workflow](../pipelines/workflow.md) and [orchestration workflow](../orchestration/workflow.md).

## `mt5-compile-pisl`

Validate or compile a PISL source into pipeline YAML and its provenance manifest; compilation is not pipeline execution.

```text
mt5-compile-pisl [-h] [--module-root MODULE_ROOT]
                        [--output-dir OUTPUT_DIR] [--validate-loader]
                        {validate,compile} source
```

See [compilation](../pipelines/compilation.md) for context and examples.

## `mt5-run-pipeline`

Execute or dry-run a model pipeline with the selected model definition and project context.

```text
mt5-run-pipeline [-h] [--project-root PROJECT_ROOT] [--dry-run]
                        [--rebuild STAGE] [--rebuild-from STAGE] [--no-cache]
                        definition
```

See [execution](../pipelines/execution.md) for context and examples.

## `mt5-run-ml-folds`

Execute configured machine-learning folds with the declared project root.

```text
mt5-run-ml-folds [-h] --config CONFIG --project-root PROJECT_ROOT
                        [--output OUTPUT] [--fold-start FOLD_START]
                        [--fold-end FOLD_END] [--dry-run]
```

See [folds](../machine-learning/folds.md) for context and examples.

## `mt5-analyze-ml-folds`

Analyze existing fold results according to the supplied configuration.

```text
mt5-analyze-ml-folds [-h] --config CONFIG --project-root PROJECT_ROOT
                            [--fold-start FOLD_START] [--fold-end FOLD_END]
                            [--output OUTPUT]
```

See [folds](../machine-learning/folds.md) for context and examples.

## `mt5-export-ml-signals`

Export ML signals from the configured evaluation workflow.

```text
mt5-export-ml-signals [-h] --config CONFIG --project-root PROJECT_ROOT
                             [--output OUTPUT]
```

See [evaluation](../machine-learning/evaluation.md) for context and examples.

## `mt5-audit-ml-signal-hours`

Audit signal timestamps and hours against the configured workflow.

```text
mt5-audit-ml-signal-hours [-h] --config CONFIG --project-root
                                 PROJECT_ROOT [--input INPUT]
                                 [--output OUTPUT]
```

See [evaluation](../machine-learning/evaluation.md) for context and examples.

## `mt5-compare-evaluations`

Compare evaluation outputs with the selected metric and output format.

```text
mt5-compare-evaluations [-h] [--format {table,json}] [--sort METRIC]
                               [--ascending]
                               inputs [inputs ...]
```

See [evaluation](../machine-learning/evaluation.md) for context and examples.

## `mt5-compile-orsl`

Validate or compile ORSL into orchestration configuration and its provenance manifest.

```text
mt5-compile-orsl [-h] [--module-root MODULE_ROOT]
                        [--output-dir OUTPUT_DIR] [--skip-loader-validation]
                        {validate,compile} source
```

See [compilation](../orchestration/compilation.md) for context and examples.

## `mt5-orchestrate`

Run an orchestration with a selected configuration or repository-based definition, roots and runtime options.

```text
mt5-orchestrate [-h] [-c CONFIG] [--models-root MODELS_ROOT]
                       [--orchestrations-root ORCHESTRATIONS_ROOT]
                       [--model MODEL_ID] [--symbols SYMBOLS [SYMBOLS ...]]
                       [--timeframes TIMEFRAMES [TIMEFRAMES ...]]
                       [--train PERIOD] [--validation PERIOD] [--test PERIOD]
                       [--forward PERIOD] [--variant VARIANTS] [--seed SEED]
                       [-j JOBS] [--pipeline-command PIPELINE_COMMAND]
                       [--project-root PROJECT_ROOT] [--store-dir STORE_DIR]
                       [--source SOURCE] [--revision REVISION]
                       [--ea-root EA_ROOT] [--artifact-root ARTIFACT_ROOT]
                       [--run-id RUN_ID] [--timeout SECONDS]
                       [--max-runs MAX_RUNS] [--dry-run | --no-dry-run]
                       [--resume | --no-resume] [--force | --no-force]
                       [--fail-fast | --keep-going] [--tag TAGS]
                       [--log-level {DEBUG,INFO,WARNING,ERROR}]
                       [--walk-forward | --no-walk-forward]
                       [--wf-train-months WF_TRAIN_MONTHS]
                       [--wf-validation-months WF_VALIDATION_MONTHS]
                       [--wf-test-months WF_TEST_MONTHS]
                       [--wf-step-months WF_STEP_MONTHS]
                       [orchestration]
```

See [execution](../orchestration/execution.md) for context and examples.
