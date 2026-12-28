# ORSL language reference

Orchestration Specification Language (ORSL) describes existing
orchestration, simulator-workload and execution-profile mappings.
Files end in `.orsl`. The grammar shares the Common DSL frontend
with [PISL](../pipelines/pisl.md), but uses its own backend checks.

## Supported declarations

| Declaration | Generated runtime configuration |
| --- | --- |
| `experiment name { ... }` | Orchestration YAML |
| `orchestration name { ... }` | Orchestration YAML |
| `pipeline name { ... }` | Simulator-evaluation workload YAML |
| `execution name { ... }` | Execution-profile YAML |

An ORSL `experiment` declaration is a container for an orchestration
configuration. Its nested `experiment` field, when used, selects
a window-expansion policy. An explicit `periods` mapping is a
valid alternative to that nested field.

## Syntax

```text
module tutorial.explicit

orchestration example {
    schema_version: "1.0"
    model: {kind: model_set, id: tutorial_set}
    market {
        symbols: [TESTFX]
        timeframes: [M1]
    }
    periods {
        train: {from: "2025-01-01", until: "2025-06-30"}
        validation: {from: "2025-07-01", until: "2025-08-31"}
        test: {from: "2025-09-01", until: "2025-12-31"}
    }
    run: {jobs: 1, resume: false, max_runs: 8}
    tags: ["tutorial"]
}
```

Property values use lists, inline maps, booleans, numbers and
identifiers or quoted strings. Anonymous nested blocks such as
`market { ... }` lower to mappings. Line breaks or semicolons
separate block entries; use commas inside maps and lists.

Quote paths, dates, filenames and identifiers containing punctuation
that would otherwise be parsed as syntax. Comments use the same
common syntax as PISL. The declaration name supplies the ID unless
an explicit ID property is provided.

## Orchestration fields

| Field | Role |
| --- | --- |
| `schema_version` | Use string `"1.0"` |
| `id` | Logical configuration identity |
| `description`, `tags` | Documentation and metadata |
| `model` or `pipeline` | Exactly one workload reference |
| `execution` | Optional execution profile reference |
| `market` | Nonempty symbol and timeframe lists |
| `periods` or `experiment` | Exactly one time-selection contract |
| `variants` | Explicit variant identifiers |
| `run` | seed, jobs, resume, fail_fast, max_runs, timeout_seconds |
| `evaluation` | Existing configuration field; not arbitrary evaluator code |

Some accepted mapping fields, including reference `params`, are
not generic parameter-sweep or template expansion instructions.
Use the concrete runtime contracts described in this chapter.

## Workload and execution declarations

A model-free simulator workload uses:

```text
pipeline ea_review {
    schema_version: "1.0"
    kind: simulator_evaluation
    execution: {profile: local_ea}
    evaluation: {metrics: [trades, net_profit]}
}
```

A separate execution declaration describes the environment:

```text
execution local_ea {
    schema_version: "1.0"
    ea: {artifact: "my_ea.so"}
    simulator {
        executable: "mt5sim-cpp"
        market_data: {source: dukascopy}
    }
}
```

These are configuration examples, not bundled EA artifacts.
The model-free profile must omit inference (or use an empty mapping).
Refer to [Simulator workloads](simulator.md) for a complete
repository layout and simulation-period selection.

## Shared frontend versus backend support

The shared lexer, parser, type analysis and module resolver recognize
common language constructs. The ORSL backend in v1.1.0 generates
explicit configurations. Imports can resolve explicitly declared
module sources, but imported orchestration templates are not
automatically instantiated and emitted. Do not assume that every
PISL convenience declaration has an ORSL equivalent.

Existing technical mappings are the compatibility baseline.
Prefer explicit configuration fields and use the compiler's
default loader validation to catch unsupported constructs.

## Documentation metadata

Descriptions and tags that belong to a runtime configuration are
preserved in YAML. Research-only documentation such as hypotheses,
rationale, limitations and provenance can be recorded in the separate
DSL manifest. They are not model parameters and do not execute
an experiment.
