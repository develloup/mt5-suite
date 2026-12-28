# Research

<!-- release-review-required -->

> **Draft:** Review against the latest published stable release before publication.

Research in MT5 Suite v1.1.0 provides historical data analysis through
`mt5-research`, part of `mt5-trading-research-py`. It consumes market
observations and produces evidence for subsequent research decisions.
It does not execute broker orders or train a production model.

## Choose a workflow

| Task | Interface | Start here |
| --- | --- | --- |
| Learn the tool without market data | `demo` | [First experiment](workflow.md) |
| Define statistical questions using market objects | `query run` (MRQL or JSON-v2) | [MRQL language](mrql.md) |
| Inspect the runtime surface | `query capabilities` | [Objects](objects.md) |
| Sweep explicit parameters | `query discover` | [Discovery](discovery.md) |
| Compare saved MRQL outcomes | `query compare` | [Results](results.md) |
| Produce structured market profiles | `run` (classic JSON) | [Classic research](classic.md) |
| Repeat classic analysis across cases and instruments | `study` | [Studies](studies.md) |
| Investigate existing profiles and label integrity | Analysis subcommands | [Post-analysis](analysis.md) |
| Integrate research into Python programs | Research package | [Python API](python-api.md) |

MRQL is a declarative, candle-based query language. The classic JSON
interface has its own typed research modes, output formats, and study
runner. A classic query is not an MRQL query in JSON notation.

A typical research cycle is:

1. Acquire, convert and verify data using the [MarketStore tools](../market-data/index.md).
2. Specify the source, symbol, timeframe, observation interval and revision.
3. Choose an event and measurable outcome, then validate the definition.
4. Calculate event statistics and, where needed, forward outcomes.
5. Check sample counts, missing data, stability and independent validation.
6. Retain the query, input identity and results together; use the evidence
   to design subsequent simulation or model experiments.

Use [the CLI reference](cli.md) for all shipped commands. All examples
in this chapter are independently constructed demonstrations, not
released production research, strategies, or investment recommendations.
Actual research definitions, results, models and private configuration
are not supplied with the documentation.
