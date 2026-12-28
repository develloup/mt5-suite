# Reproducibility and version compatibility

<!-- release-review-required -->

> **Draft:** Review against the latest published stable release before publication.

## What makes a run reproducible?

A command by itself is not a complete run description. It is interpreted by a
specific software version against particular input data and configuration.
Even two commands with identical arguments may use different local files,
dependency versions or provider observations.

Record the effective inputs before comparing results. The exact metadata
generated automatically by each tool is described in the release-specific
reference.

| Identity | Why it matters |
| --- | --- |
| Suite release | Identifies the compatible packaged component baseline |
| Component and ABI information | Determines which runtime, plugin or model format can be consumed |
| Data source and coverage | Identifies observations and possible gaps |
| Calendar and timeframe | Determines historical bar boundaries |
| Effective configuration | Captures parameters, defaults and overrides |
| Model or module artifact | Identifies the actual compiled or trained input |
| Execution range and warm-up | Distinguishes evaluated observations from preparatory history |
| Output/report location | Allows results to be traced to the producing run |

## Keep formats, APIs and package versions separate

A Suite release version identifies the distributed baseline. A data or model
schema version identifies the serialized structure of an artifact. An API or
ABI version identifies the interface exposed by a component. These are
different compatibility contracts.

```mermaid
flowchart TD
    Release["Suite stable release"] --> Components["Versioned components"]
    Components --> StoreReader["Store reader"]
    Components --> ModelRuntime["Model runtime"]
    Components --> SimHost["Simulator host"]
    Data["Data schema / format"] --> StoreReader
    Model["Model artifact format"] --> ModelRuntime
    Plugin["EA or indicator ABI"] --> SimHost
```

The release identity alone does not make an arbitrary older data store,
model artifact or plugin compatible. Check each relevant interface before
reusing material from another release. If a data migration or rebuild is
necessary, preserve existing data until the new store has been validated.

## Comparing two historical runs

1. Hold the input dataset, interval and calendar policy constant.
2. Record the EA/model identity, parameters and effective execution settings.
3. Identify the intentional difference between the two runs.
4. Save the outputs separately.
5. Compare the same metrics over aligned intervals and examine diagnostics.

If you change several variables at once, you may not be able to attribute the
difference to a particular change. Historical results should also not be
treated as a forecast of live performance.

## The handbook and stable releases

The [release scope](../release-scope.md) identifies the stable release
documented by the handbook. A feature found in a newer repository checkout
must not be treated as available in that release. The released commands,
component inventories and runtime contracts take precedence over a conceptual
architecture diagram.

Candidates and development branches are intended for validation and further
development. This handbook is only published after its content has been
checked against the published stable release.
