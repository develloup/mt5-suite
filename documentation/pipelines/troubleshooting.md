# Pipeline troubleshooting

First reproduce the problem on the smallest practical pipeline.
Determine whether the failure occurs in compilation, planning,
execution, cache restore or a downstream evaluation.

| Problem | Check |
| --- | --- |
| PISL rejected | Suffix, source span, declaration syntax and typed arguments |
| Import not found | Explicit module root, matching module declaration, alias and export |
| Unknown feature/label | Registered factory name and parameter contract in installed Common |
| No concrete exports | Instantiate at least one template or define a concrete model/modelset |
| Compile refuses destination | Choose a fresh output directory; do not overwrite prior outputs |
| Runtime definition rejected | Run compiler with `--validate-loader`; inspect generated mapping |
| Missing artifact or cyclic graph | Compare every `requires` key to its unique producer |
| Unsupported stage type | Check the v1.1.0 built-in registry, not just StageType names |
| File missing | Resolved project root, naming components and file extension |
| No candles/ticks | Source, store root, symbol, timeframe, calendar, periods |
| Prediction rejected | Explicit input selector, feature schema and complete model artifact |
| Cache unexpectedly missed | Source revision/file, stage config, dependency hashes and persistence |
| Suspect cache hit | Verify data identity; use rebuild controls for a controlled comparison |
| Chunk context failure | Increase correct context or return to full-frame execution |
| Streaming join fails | Matching timestamps and chunk boundaries across inputs |
| Trainer unavailable | Installed backend, Python 3.12 environment and hardware compatibility |
| Simulation fails | Compatible executable, EA/library paths and actual market data |

## Isolate the layer

```bash
mt5-compile-pisl validate demo.pisl
mt5-compile-pisl validate demo.pisl --validate-loader
mt5-run-pipeline generated/sample.yaml --project-root "$PWD" --dry-run
```

If all three succeed, investigate runtime inputs, not merely syntax.
For the synthetic example, use the known file path from
[First pipeline](workflow.md) before substituting real instruments.

When measuring cache behavior, run once in a new disposable project,
run again without modifications and compare the stage status.
Then alter only one relevant setting. Recompile to a fresh directory
and keep the same explicit project root.

## Reporting an issue

Include:

- Suite and component version, Python version and platform.
- Exact command, complete error and stage ID.
- Minimal independently authored PISL or YAML reproducer.
- Expected and actual execution order or artifact schema.
- Data source and range, with a small synthetic reproducer if possible.
- Whether the result differs with a forced rebuild.
- For chunked execution: window, context and physical chunk layout.

Do not attach private research queries, strategy definitions, model
weights, client data, access tokens or cache archives to a public
issue. A minimal synthetic fixture is usually more useful.
