# Compilation and provenance

## Compiler CLI

```bash
mt5-compile-pisl --help
mt5-compile-pisl validate demo.pisl
mt5-compile-pisl validate demo.pisl --validate-loader
mt5-compile-pisl compile demo.pisl --output-dir generated --validate-loader
```

| Argument | Contract |
| --- | --- |
| `validate` | Analyze and generate mappings in memory; no output files |
| `compile` | Validate and write generated YAML and manifest |
| `source` | PISL entrypoint with suffix `.pisl` |
| `--module-root PATH` | Explicit root for dotted imports; repeatable |
| `--output-dir PATH` | Required for compile, forbidden for validate |
| `--validate-loader` | Also validate via the existing pipeline loader; provide complete relevant market context |

Normal validation already checks generator and provenance contracts.
Loader validation adds checks against the runtime mapping schema.
Neither command reads an entire market dataset, starts training or
executes a stage.

Compiler errors return a nonzero exit status. Invalid command-line
usage is handled by the argument parser.

## What happens during compilation

1. Read the entrypoint and resolve explicit imports.
2. Parse into a source-positioned syntax tree.
3. Analyze symbols, types and backend-specific contracts.
4. Bind concrete model instances and their nested reusable definitions.
5. Generate mapping structures for models and modelsets.
6. Optionally invoke the pipeline loader.
7. Validate provenance metadata and, for compile, write YAML and JSON.

The AST is not the execution plan. The generated structures feed
the same loader and plan compiler as hand-written YAML.

## Output safety

Use a fresh destination for each compilation. The writer refuses
collisions and existing target files and checks output path safety.
It serializes before writing and attempts cleanup on ordinary write
failure. This is not a fully atomic multi-file transaction across
a crash or filesystem failure.

Do not hand-edit generated files and expect their provenance to still
describe them. For explicit changes, edit the source and regenerate.
You can also author YAML directly if you do not require PISL;
the engine supports existing explicit configurations.

## Provenance manifest

The separate `dsl-manifest.json` records source module identities,
source SHA-256 fingerprints, documented exports and generated file
hashes. It is an audit record, not a signature, and does not attest
to the profitability or correctness of any strategy.

Technical stage definitions and research metadata have different roles.
Changes to a rationale or hypothesis can change the manifest without
changing the technical definition hash used by the runtime. In
contrast, changing a factory parameter can change the configuration
and invalidate affected cache entries.

Keep the following together when archiving an experiment:

- PISL source and all imported modules.
- Exact generated YAML and the corresponding manifest.
- Suite release and installed dependency versions.
- Market data source and retained MarketStore revision, or checksums
  for exported input files.
- Runtime context, configuration, trained artifacts and results.

The DSL manifest does not replace these runtime records.

## Explicit YAML conversion

The Python function
`mt5_trading_pipeline.dsl.render_explicit_pipeline_dsl`
renders an existing mapping into conservative explicit PISL.
It is useful for migrating independently authored YAML configurations.
It does not infer a reusable template family or recover the original
source comments. See [Python API](api.md).
