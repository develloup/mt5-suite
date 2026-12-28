# Testing user applications

Test the part of your application you are developing, not merely
whether the suite is installed. Each tool boundary offers different
observable evidence.

## Suggested verification stages

| Area | Small reproducible test |
| --- | --- |
| Acquisition and conversion | Known synthetic tick/candle counts and store verification |
| MarketStore consumer | Exact source, UTC interval, revision and row count |
| MRQL | Validate and compare an independently known measurement |
| Feature/label calculation | Expected values, warm-up, future-label boundaries |
| Pipeline | Validate source, inspect resolved graph, execute a small input |
| Orchestration | Inspect member count, run-specific metadata and resume status |
| EA | Compile, check ABI, observe first event and clean deinitialization |
| Indicator | Numeric output on known bars, plot and history reset |
| Native inference | Library load, canonical artifact load, vector parity, completed-candle parity |
| Strategy simulation | Fixed inputs, market/time context, account settings and complete report |

A passing static check cannot replace a runtime test. A completed
runtime test cannot prove a strategy generalizes. Use controlled
inputs and clear expected results rather than assuming a profit
or a particular trade count.

## Isolate an application failure

Start with the exact installed release and a new output directory.
Reduce the market range and configuration to the smallest case
that still reproduces the failure. Keep the original result
and logs. Change one parameter at a time.

For native code, compare pure numerical calculations independently
of the SDK callbacks. Use [SDK testing and debugging](../sdk/testing.md)
to diagnose user modules. For model integration, use
[Inference diagnostics and parity](../inference/parity.md).

For automation, distinguish an accepted PISL/ORSL source,
a resolved graph, a successful child process, and the presence
of the requested output artifact. Cache reuse and run resume
are separate execution policies; inspect both before comparing
two runs.

## What to keep

Retain application source, input definitions, generated
configurations, exact dependency/release versions, data identity,
expected outcomes and test results. For a fitted model preserve
the complete artifact and its preprocessing state. Record
effective trade and simulation settings separately.

When sharing an issue, use a small synthetic reproducer and
redact private inputs. See [Troubleshooting](../troubleshooting/index.md)
for tool-specific diagnosis and reporting.
