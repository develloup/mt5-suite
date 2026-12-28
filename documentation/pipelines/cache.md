# Artifacts and caching

A stage result can live in the run's in-memory artifact store and
can also be retained durably. The standalone runner creates the
default build runtime with project root, pipeline namespace and
technical definition hashes.

## What is reused

The build coordinator computes signatures using relevant configuration,
stage implementation version, dependency definition hashes, upstream
artifact identities and supported source fingerprints. MarketStore
dependencies include the store identity and revision information.
A change to the input may invalidate downstream results; unchanged
independent stages may remain reusable.

Persistence handlers are selected by artifact key. Common tabular
artifacts, including candles, features, labels, datasets, splits
and predictions, use project tabular persistence. Other supported
objects may use pickle persistence. The model artifact uses
directory persistence.

Not every stage and artifact is cacheable. The default stage build
policies and persistence contracts determine when a result can
be retained. A stage type without a cacheable policy should not
be assumed to participate in durable reuse.

## Cache location

The project contains `.pipeline-cache/`. Content-addressed shared
tabular cache entries use internal signature-derived directories,
with cache data and accompanying metadata. Model directories and
other persisted results have different handlers.

Do not use the cache layout as an export API or edit the signature
metadata. Cache entries are implementation data, not a replacement
for the original PISL, YAML, market dataset or model artifact.

!!! warning "Trusted cache only"
    Some persistence formats use Python pickle. Never load a cache
    from an untrusted source. Keep caches private and rebuild them
    from trusted inputs instead of distributing them.

## Rebuild controls

Using the tutorial pipeline:

```bash
mt5-run-pipeline generated/sample.yaml --project-root "$PWD" --rebuild changes
mt5-run-pipeline generated/sample.yaml --project-root "$PWD" --rebuild-from changes
mt5-run-pipeline generated/sample.yaml --project-root "$PWD" --no-cache
```

| Switch | Current-run policy |
| --- | --- |
| None | Normal compatibility checks and reuse |
| `--rebuild changes` | Ignore the hit for that stage |
| `--rebuild-from changes` | Ignore hits for that stage and the remaining plan suffix |
| `--no-cache` | Ignore existing hits for every stage |

The suffix is based on the actual topological order, not solely
the transitive descendants of the selected stage. These controls
do not remove persistent entries or disable writing all future
cache results. A forced rebuild does not imply that every downstream
stage will miss independently: inspect the reported cache status.

## Interrupted writes and recovery

The persistence implementation uses safe write/commit patterns
for supported artifact formats. A failed producer must not silently
replace a committed tabular result with a partial stream. Metadata,
chunk structure and cache compatibility are checked when results
are restored.

If a run was interrupted, first retry with the same inputs and
inspect the status. If a suspect stage is reused, rebuild the
stage or the appropriate suffix. Avoid concurrent manual edits to
cache files or the source store.

If you need to discard a disposable tutorial cache, stop all
processes using that project before removing its cache directory.
This is different from removing the real MarketStore or durable
model artifacts. Back up important results separately.

## Cache versus provenance

A definition hash represents technical configuration. A PISL
manifest describes source and generated files. Neither replaces
the other: changes to explanatory metadata need not change
technical identity, while a changed market source can invalidate
execution results without changing the source language.

See [Compilation](compilation.md) and [Chunked execution](streaming.md)
for provenance and streaming persistence respectively.
