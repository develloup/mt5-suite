# Simulated accounts, orders and execution

<!-- release-review-required -->

> **Draft:** Review against the latest published stable release before publication.

The simulator models a local account, historical bid/ask quotes and native
EA trade requests. All account amounts and orders in this chapter are
simulation variables, not live trading instructions.

## Account concepts

| Concept | Meaning |
| --- | --- |
| Balance | Realized account amount after booked changes. |
| Equity | Balance plus the current marked value of open positions under the simulation model. |
| Margin | Reserved amount associated with positions/orders under the configured model. |
| Free margin | Amount remaining available after margin use. |
| Margin level | Equity relative to used margin, normally expressed as a percentage when margin exists. |
| Deposit | Starting account balance for an independent test. |

Fallback account settings are 10000 EUR, leverage 100, lot size 0.10,
hedging margin mode and percent stop-out mode. These are simulator defaults,
not a real broker account. The TOML and CLI/GUI settings may override them.

Margin mode, account currency, symbol contract size, tick value, margin
and execution permissions affect trade calculations and API values. The
runtime includes synthetic defaults when broker specifications are missing.
For a meaningful parity test configure the reference broker's actual
available symbol/account properties.

## Orders, deals and positions

| Entity | Meaning |
| --- | --- |
| Order | Request to execute a transaction or pending instruction. |
| Deal | Actual execution or booked transaction in the simulated history. |
| Position | Current exposure resulting from one or more executions. |

One order can cause more than one deal. A position can be increased,
partially closed or reversed depending on the selected margin mode. Ticket
identities of orders, deals and positions are different; use the associated
IDs when correlating events.

Netting models a single net position per symbol; the hedging model permits
individual opposing positions subject to account policy. Exchange mode is
also a supported account configuration value; do not infer full exchange
matching or liquidity mechanics from its name.

The covered execution/history surface includes market requests, pending
orders, partial fills, expiry/cancellation, stop-loss/take-profit behavior,
netting transitions, close-by, transaction notifications and history
selection. Not every execution policy, broker rule or MQL5 trade request
is guaranteed to have identical terminal behavior.

## Price and spread

For ordinary bid/ask market execution, a buy generally enters at ask and
a sell at bid. The opposite side is relevant when exiting. Spread is part
of the observed market quotes; bid and ask should not both be replaced with
a candle close during a tick-based test.

Slippage is an absolute price offset, not a number of points. Commission
per lot is configured separately. The actual filling, fees, margins and
return codes are governed by the simulator implementation and symbol
settings. Metadata fields such as swaps do not guarantee identical
broker charging schedules.

### Delay stress

The delay stress configuration uses a fixed historical quote delay plus
optional deterministic jitter. The simulated execution quote is selected
from the first historical tick at or after the requested delayed time.
Normal series visibility remains tied to the replay rather than the
future execution quote.

For example, to compare two test scenarios using the same installed EA,
run the CLI example in [CLI](cli.md) once with no additional stress and
then with these explicit options and a different output directory:

```text
--stress-quote-delay-ms 100
--stress-quote-delay-jitter-ms 50
--stress-seed 42
```

These numbers are arbitrary simulation inputs. They should not be treated
as measurements of any real broker latency. The GUI Delay control
includes no latency, fixed values, a random 1–1000 ms option and custom
fixed delays. The separate reserved Stress & delays tile does not add
another runnable test mode.

## Investigate a rejected order

Inspect the EA's reported return codes, journal and account state.
Common causes include incompatible symbol policy, invalid volume/step,
insufficient margin, missing quote data or incompatible input parameters.
A zero-trade result may simply reflect the EA's conditions.

Verify these groups of inputs before comparing execution with another
environment:

- Account currency, leverage, margin/stop-out modes and limits.
- Symbol identity, provider, calculation mode and volume rules.
- Tick size, digits, point, contract size and stop/freeze levels.
- Current historical quote, spread, request size, order type and filling mode.
- Slippage, commission, delay and stress seed.

See [Simulator configuration](configuration.md) for the settings; see
[Results](results.md) for history and reporting.
