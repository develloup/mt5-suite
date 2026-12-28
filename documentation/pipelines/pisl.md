# PISL language reference

Pipeline Specification Language (PISL) is a declarative source format
for pipeline definitions and modelsets. Files use the `.pisl` suffix.
The shared lexical and type system is also used by ORSL, but the
backend decides which declarations and contracts are meaningful.

## Source structure

```text
module tutorial.language

# A compile-time constant
const PERIOD: int = 5

model demo {
    market {
        symbol: TESTFX
        timeframe: M1
        periods: [2025]
    }
    stage input {
        type: data.load
        produces: [candles]
        config: {extension: csv}
    }
    stage calculated {
        type: features.compute
        requires: [candles]
        produces: [features]
        features {
            change = return(period: PERIOD, source: bid_close)
        }
    }
}
```

This definition is a small standalone variant of the
[first pipeline](workflow.md). It can be compiled without training.
The compiler resolves the constant and writes explicit stage mappings.

## Syntax at a glance

| Construct | Example |
| --- | --- |
| Module name | `module tutorial.language` |
| Import | `import tutorial.shared as shared` |
| Export | `export featureset reusable { … }` |
| Constant | `const PERIOD: int = 5` |
| Named declaration | `model demo { … }` |
| Parameter | `period: int = 5` |
| Instance | `model other = template(period: 8)` |
| Key/value | `type: data.load` |
| List | `[candles, features]` |
| Mapping | `{extension: csv}` |
| Factory call | `return(period: 1, source: bid_close)` |
| Reuse | `use shared.reusable(period: 5)` |

Line breaks or semicolons separate block entries. Lists and maps use
commas. The parser accepts `#`, `//` and block comments
(`/* … */`), quoted strings and triple-quoted strings. Quote paths and
strings containing punctuation or spaces. A dotted unquoted identifier
can represent a factory or module symbol rather than a filesystem path.

## Values and types

| Type | Intent |
| --- | --- |
| `int` | Integral value |
| `float` | Numeric value, including compatible integers |
| `bool` | Boolean |
| `string` | Text |
| `bars` | Nonnegative integer bar count |
| `duration` | Time interval |
| `probability` | Number between zero and one |
| `date` | Calendar date |
| `list` | Ordered collection |
| `map` | Key/value collection |

These are shared DSL types. A parameter accepted by the common type
system must still satisfy its backend factory or stage contract.
For example, a return feature's period is a bar count rather than
an arbitrary duration. A duration is not automatically converted to
a number of market sessions.

Compile-time constants and pure constant expressions are evaluated
where supported. PISL is not Python: no arbitrary imports of Python
modules, callbacks, or arbitrary arithmetic over price series can be
executed by declaring a feature expression.

## Top-level declarations

- `model` or `pipeline`: concrete or parameterized pipeline blocks.
- `featureset`: reusable feature declarations.
- `labelset`: reusable label declarations.
- `trainerconfig`: reusable trainer configuration.
- `modelset`: a collection of model references for orchestration.
- `const`: a static value.
- `module`, `import`, `export`: explicit source organization
  and symbol visibility.

A parameterized model is a template. It is instantiated with named
arguments to produce concrete configurations. A module import does
not imply execution of the imported model.

## Stage configuration

Every stage has an identifier and a `type`. It can declare
`requires`, `produces` and a `config` mapping. Use explicit
configuration when a stage does not have a dedicated convenience
construct. The dedicated constructs `features { … }`,
`labels { … }` and `training { … }` lower into the appropriate
stage configuration; they do not create new runtime stage types.

The compiler's feature and label catalog is based on the installed
Common registries. A short function name such as `return` is resolved
in the relevant factory category; fully qualified identifiers remove
ambiguity. Each call is checked for its supported parameter names and
types. The runtime later computes the values on actual data.

Do not mix explicit `config.items` with a convenience block that
also supplies items. Prefer one representation to avoid collisions.

## Documentation fields

Use descriptive metadata to explain intent and limitations. PISL
supports structured documentation including description, rationale,
hypothesis, limitations and provenance; the compiler records
research documentation separately from technical runtime configuration.
See [Compilation](compilation.md).

## Scope

Validation understands declarations, binding and backend contracts.
It does not execute time series calculations or simulate an EA.
Use the generated YAML and the runner to check execution.

See [Reusable definitions](composition.md) for templates and modules
and [Modelsets](modelsets.md) for grouping concrete configurations.
