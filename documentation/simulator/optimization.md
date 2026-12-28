# Program inputs, SET files and optimization

<!-- release-review-required -->

> **Draft:** Review against the latest published stable release before publication.

The input descriptor of a native program defines its input names, types,
defaults and optionally optimization ranges, labels and discrete choices.
Use the program's own inputs rather than assuming all EAs expose a standard
lot size, signal threshold or timeframe input.

## Single input configuration

1. Select the program in Strategy Tester.
2. Open Inputs. Review Variable and Value.
3. Edit current values using the appropriate control (numeric, Boolean,
   choice or string).
4. Select **Load...** to import a SET file, **Save...** to export it or
   **Reset** to restore program defaults.
5. Run Single test or Indicator to use the current Value column.

Loading a SET preset replaces the current preset; absent inputs revert
to program defaults, and unknown preset names are skipped with a warning.
Inspect the actual program metadata and the journal.

The CLI supports the same SET values:

```bash
mt5sim-cpp run --ea "$EA" --ea-set ./my-inputs.set \
  --root-dir "$MT5_ROOT" --market-data-dir "$MT5_STORE" \
  --symbol EURUSD --timeframe M5 --calendar-mode utc \
  --start 02.07.2025 --end 02.07.2025 \
  --output-dir "$MT5_OUTPUT_ROOT/Backtests/set-example"
```

The SET file must be created for the selected EA. Repeat
`--ea-config KEY=VALUE` for explicit overrides; these win over the preset.

## SET file format

A SET file stores original program input names even when the GUI shows
friendlier captions. The simple form is one `name=value` per line.
An optimization form is `name=value||start||step||stop||Y` (selected)
or the same with `N` (not selected). For illustration, a program could
define integer input ExampleCount and Boolean input ExampleFlag:

```text
; Illustrative inputs, not DemoEA input names.
ExampleCount=2||1||1||3||Y
ExampleFlag=true||false||0||true||Y
```

Only use names and types actually accepted by your own module. SET supports
UTF-8 with or without BOM and BOM-marked UTF-16 LE/BE, LF/CRLF, semicolon
comments and empty values. The GUI exports UTF-16 LE with BOM and CRLF.
Duplicate names and malformed encodings are errors. Numeric values use
locale-independent notation; use decimal points. Boolean and declared
enumeration choices use their stored values, not translated captions.

An optional simulator-specific comment
`; MT5SIM max_steps ExampleCount=1` caps increments for that input while
remaining a comment for other SET consumers.

## Complete optimization

Choose **Complete optimization** from Overview. The tester selects the
Cartesian product of checked inputs, rather than running only a sequence
of changes to one value.

| Column | Meaning |
| --- | --- |
| Variable | Input name and checkbox for inclusion in the range sweep. |
| Value | Current value. Unchecked inputs remain at this value. |
| Start value | First value in the range. |
| Step size | Positive numeric increment; implicit for Boolean and enumerated choices. |
| End value | Inclusive upper range bound, if reached by the step. |
| Number of steps | Optional maximum increments after Start. Empty = no extra cap; 0 = only Start. |

Strings have no synthesized range. Boolean choices enumerate false/true;
enumerations with declared choices traverse declaration order. Not all
integer values are necessarily valid enumerated choices.

Program-provided range metadata and explicit SET fields take precedence.
For positive numeric defaults without metadata, the GUI can fill a range
from Value to 10 × Value, step 1 for integer or Value/10 for double. For
zero or negative values it keeps a one-value range unless an explicit bound
is provided. These are suggestions, not strategy recommendations or
program-level input validation.

### Worked range example

Suppose a compatible program exposes an integer with choices 1, 2, 3 and
a Boolean flag with both choices. With both selected there are 3 × 2 = 6
combinations. An integer cap of one increment instead yields 1, 2 and
four combinations overall.

Complete optimization is sequential, with a fresh program/runtime/account
per combination and a common store revision. A limit of 100,000
combinations prevents overly large plans. Visual mode is disabled. A
failed pass stops the batch; Stop cancels it. Results are visible in
Optimization with pass, inputs, net profit, forward net profit and status.
Individual artifacts are isolated by batch and pass.

The CLI runtime flags can mark a run as an optimization pass, but cannot
enumerate ranges on their own. Controller-level OnTesterInit, OnTesterPass
and OnTesterDeinit frame collection is not connected to the GUI batch.

## Forward period

Forward selects a second, separate test period from the inclusive broker
date interval.

| Choice | Period allocation |
| --- | --- |
| No | Entire range is regular backtest. |
| 1/2, 1/3, 1/4 | Last ceiling(number of calendar days / denominator) days are forward. |
| Custom | Chosen broker date is first forward day. |

For 01.07.2025 through 08.07.2025, a 1/4 selection creates July 1–6 regular
and July 7–8 forward. July 7 belongs only to the forward pass. Calendar days
are counted even if markets are closed. Custom outside the range can
result in only a regular or only a forward pass; empty passes are skipped.

Backtest and forward are separate simulations, not a continuous account
carried into the second period. In complete optimization each combination
also runs its configured forward period; it is not restricted to the best
regular pass. Output folders distinguish the two periods. Inspect the
Backtest and Forward tabs independently.

A forward split is a method for comparing a parameter configuration across
periods, not proof of robustness. Do not repeatedly choose inputs using
the same forward result and then describe that period as unseen.
