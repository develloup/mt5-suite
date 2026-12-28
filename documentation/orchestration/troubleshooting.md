# Orchestration troubleshooting

Isolate the problem before retrying an entire experiment. ORSL
compilation, repository resolution, context expansion, child
execution and evaluation association are separate steps.

| Symptom | First check |
| --- | --- |
| ORSL rejected | Declaration, schema version, required fields and source spans |
| Generated YAML already exists | Choose a new output directory |
| Model repository not found | Explicit root must contain models/ |
| Orchestration repository not found | Root must contain orchestrations/ and executions/ |
| Model file missing | Standalone file ID includes its filename; modelset directory requires manifest |
| Modelset has no active members | Check conditions against concrete symbol, timeframe and periods |
| Unknown when key | Supported selectors are symbols, timeframes and periods |
| Unexpected expansion size | Market matrix, variants, windows and active members |
| Run limit rejected | Increase cap only after inspecting the actual planned matrix |
| Dry run succeeds but execution fails | Inspect child YAML, worker executable, data and paths |
| Unexpected skip | Completion marker and resume/force settings |
| Force still reuses stages | Pipeline stage cache is distinct from run resume |
| Child process fails | Member stderr.log, stdout.log and FAILED marker |
| Missing model binding | Confirm complete persistent training artifacts and profile source |
| Missing EA library | Check actual binary, project root and --ea-root |
| Simulator revision rejected | No profile revision support in this release |
| Missing simulator report | Native simulator logs and output directory |
| Modelset aggregate incomplete | Required evaluations missing or ambiguous |
| Metric not present | Evaluation stage or selected report fields do not provide it |

## Investigate a concrete run

Start by compiling ORSL with default loader validation.
Resolve one market and one period context using an explicit
artifact root and `--dry-run`. Open the actual
`pipeline.resolved.yaml` and `run.json` produced by the tool.

For a model workload, you can separately check the resolved
pipeline with:

```bash
mt5-run-pipeline /path/to/pipeline.resolved.yaml --dry-run
```

This validates stage graph contracts. It does not run the stages
or test a simulator binary.

For a simulator workload, open the persisted
`simulator.command.json` and compare the command with native
simulator usage. Confirm the native executable, EA and data
independently. The recorded command is more useful than inferring
the final invocation from the profile.

## Report reproducible failures

Provide the suite version, component version, Python environment,
command, complete error, resolved run ID and a minimal independently
authored configuration. Include the relevant child log excerpt,
which period/symbol failed, and whether the same workload succeeds
with one job and no resume.

Redact host-specific sensitive paths if necessary. Do not attach
private model definitions, trained weights, proprietary research
queries or production data to public issues. Reproduce the issue
using a synthetic graph or a user-owned minimal EA.
