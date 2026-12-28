# Domain-specific languages

<!-- release-review-required -->

> **Draft:** Review against the latest published stable release before publication.

A domain-specific language describes an aspect of a trading-system workflow
at the level of its domain rather than as an arbitrary sequence of general
programming instructions.

The Suite architecture distinguishes research queries, model or pipeline
specifications and orchestration specifications. Language availability,
grammar, compiler commands and supported declarations must be verified for
the published release; do not assume syntax seen in newer source trees
is accepted by an installed stable version.

## Choose the language by the question

| Language | Domain | What it expresses | Related guide |
| --- | --- | --- | --- |
| MRQL | Research | A question or investigation over market observations | [MRQL](../research/mrql.md) |
| PISL | Model and pipeline specification | The declarative structure of model-related processing | [PISL](../pipelines/pisl.md) |
| ORSL | Orchestration specification | A description of higher-level runs and their settings or relationships | [ORSL](../orchestration/orsl.md) |

A research result is not a model definition. A model or pipeline definition
is not an orchestration. An orchestration is not itself a trained model.

## From specification to execution

```mermaid
flowchart TD
    MRQL["Research query"] --> Query["Research query processing"]
    Query --> Findings["Research findings"]
    PISL["Model / pipeline specification"] --> CompileP["Pipeline compilation"]
    CompileP --> DefinitionP["Validated model / pipeline configuration"]
    DefinitionP --> Pipeline["Pipeline execution"]
    ORSL["Orchestration specification"] --> CompileO["Orchestration compilation"]
    CompileO --> DefinitionO["Validated orchestration configuration"]
    DefinitionO --> Orchestrator["Orchestration execution"]
    Orchestrator -. coordinates .-> Pipeline
    Pipeline --> Artifacts["Processing results and model artifacts"]
```

This is the conceptual separation of language processing and runtime
execution; exact intermediate formats and phases depend on the released
implementation. Where a compiler emits YAML, the generated YAML is a
configuration representation, not evidence that a processing job succeeded.

## Validation boundaries

Language processing can reject invalid syntax or incompatible declarations.
Runtime execution must additionally resolve concrete inputs, check compatible
data or model artifacts and perform the requested work. A configuration that
passes a schema check can still fail when an input file is unavailable or
its contents do not match the requirements.

Prefer the published language and CLI reference to copying examples from an
arbitrary development branch. Keep independently authored example definitions
and their inputs together so a tutorial can be repeated.

## Neutral usage concepts

Imagine a small set of historical candles and a question about data
coverage. A query can express the investigation. A model/pipeline
specification can describe a separate demonstration processing workflow. An
orchestration can coordinate the same demonstration for two intervals.

These examples intentionally describe the roles in prose. They are not
executable language snippets and do not disclose the project's research
queries, model declarations or orchestration definitions. The language
chapters provide release-verified syntax and commands.
