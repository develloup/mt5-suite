# Strategy Tester

<!-- release-review-required -->

> **Draft:** Review against the latest published stable release before publication.

The Strategy Tester runs compatible native programs over an inclusive
broker-calendar date range. Use it for bounded historical EA backtests,
indicator runs and complete parameter optimization.

## Test mode selector

Overview provides these mode tiles in v1.1.0:

| Mode | Availability / behavior |
| --- | --- |
| Single test | Executable: one EA input configuration. |
| Indicator | Executable: native Indicator program test. |
| Complete optimization | Executable: enumerate selected input ranges. |
| Visualization | Reserved tile; use Visual mode on an available single test instead. |
| Stress & delays | Reserved tile; Delay settings already work for supported tests. |
| Genetic optimization | Reserved; no genetic search algorithm through this tile. |
| Forward optimization | Reserved tile; ordinary forward-period splits are implemented. |
| Market scanner | Reserved; no scanner test mode. |
| Mathematical calculations | Reserved; no corresponding tester mode. |

Reserved tiles report that the mode is not implemented. They are not
promises about a later release. The CLI has its own EA-only execution
boundary.

## Tabs

| Tab | Use |
| --- | --- |
| Overview | Select test mode; inspect or restore test history. |
| Settings | Choose native program, symbol, timeframe, period, forward split and account settings. |
| Inputs | Review program inputs, load/save/reset SET presets and choose optimization ranges. |
| Optimization | Results of a complete optimization, visible for a sweep. |
| Backtest | Regular-period report, orders/deals, charts and export. |
| Forward | Results of a configured forward pass when available. |
| Journal | Program and runtime messages. |
| Simulator | Simulator status and diagnostic messages. |

Some result tabs only become visible when the corresponding result exists.
A nonvisual run can display its final chart after completion.

## Settings

| Field | Meaning |
| --- | --- |
| Program | Platform-specific native EA or Indicator module for the selected mode. |
| Symbol | Select a dataset leaf. The chooser distinguishes providers when several are available for the instrument. |
| Timeframe | Program/chart period, from M1 through MN1. |
| Period (broker) | First and last inclusive dates in the configured server clock. |
| Forward | No, 1/2, 1/3, 1/4 or Custom split. |
| Deposit | Initial simulated account balance. |
| Currency | Account currency, not necessarily either currency of the symbol. |
| Leverage | Positive account leverage ratio. |
| Delay | No latency, a fixed delay, deterministic random-delay setting or custom value. |
| Visual mode | Show the chart during replay. Complete optimization is nonvisual. |

Broker-side account and symbol metadata not exposed in these controls can
be configured using [TOML](configuration.md). Input parameters in the Inputs
tab belong to the program, not to the simulated account.

## Run controls

| Control | Behavior |
| --- | --- |
| Start | Validate settings, load program, prepare data and begin the test. |
| Pause / Resume | Request a pause or resume the simulation. |
| Step | While paused, advance through one replay tick. |
| Step candle | While paused, advance to the next candle of the selected timeframe. |
| Run until date/time… | Advance toward a specified server date/time. |
| Stop | Request cooperative cancellation. |
| New test | Return to setup for a new test. |

Visual mode is useful during development, whereas a nonvisual test can
process observations at unrestricted throughput without frequent GUI chart
updates. Tester speed choices (1/2, 1/3, 1/5, 1/10, 1/20, 1/50, 1/100)
are fractions of unrestricted replay throughput, not Market Watch's
historical-time ratios. Use the default Speed choice for unrestricted replay.
Nonvisual tester runs and complete optimization use unrestricted throughput.

The progress percentage reflects the replay, so it need not track wall-clock
work uniformly. Elapsed includes pauses; Remaining is an estimate. Startup
and large gaps can make the estimate unstable.

Stop is cooperative: a native program stuck inside a callback may not
return promptly. The configurable stop watchdog reports a timeout warning
without killing the simulation thread. Do not start a competing run or
change libraries until it has stopped. A forcibly terminated process may
not have written its final artifacts.

## Example: investigate behavior in one session

1. Prepare EURUSD ticks and candle history for July 2, 2025 and earlier
   history as needed.
2. Select Single test, the installed DemoEA and M5 with UTC calendar.
3. Set the same start and end date (02.07.2025), Forward No and Visual mode.
4. Start; pause at an interesting observation; inspect the chart and journal.
5. Step a candle or resume.
6. On completion inspect Backtest, including orders and deals.
7. Save the profile, SET file and result files if needed for comparison.

Do not expect a particular profit or number of orders from this exercise.
Its goal is to establish that program loading, data resolution and replay
work with the selected installation.

For multiple input sets and the forward period see
[Inputs and optimization](optimization.md).
