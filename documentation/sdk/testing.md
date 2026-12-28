# Testing and debugging SDK programs

<!-- release-review-required -->

> **Draft:** Review against the latest published stable release before publication.

Validate a new module through several independent checks. A successful
compile does not establish correct ABI loading, callback behavior,
numeric output, execution state or visual rendering.

## Test levels

| Level | Evidence |
| --- | --- |
| Compilation | C++23 headers, target linkage and platform/toolchain are compatible. |
| ABI check | Exported module entry point, runtime version, category, required callbacks. |
| Pure calculation | Independent numerical assertions on known input arrays. |
| Mock runtime | Controlled host callbacks, buffer registration, input validation and event logic. |
| Historical run | Actual MarketStore, runtime clock, program initialization and result. |
| GUI inspection | Plots, attach/remove lifecycle, pause/resume and chart interactions. |
| Reference parity | Controlled equivalent authorized reference environment and comparison. |

The SDK examples' CTest includes checks of EA, indicator and inference EA
exports, an inference client and custom provider. The program SDK checker
does not create a full simulator or render a chart.

## Compile/ABI checks

Use the exact SDK in a new build directory. Check compiler, package
identity and module category before diagnosing trading logic.

```bash
mt5sim-cpp ea info "$MT5_ROOT/Experts/diagnostic_ea.so" --root-dir "$MT5_ROOT"
mt5sim-cpp ea check "$MT5_ROOT/Experts/diagnostic_ea.so" --root-dir "$MT5_ROOT"
```

On Linux tools such as nm -D and ldd can help inspect the exported
`mt5sim_get_program_api` symbol and dynamic dependencies of trusted local
modules. On Windows use dumpbin /exports and /dependents in the developer
terminal. An Indicator should be inspected with the supplied program SDK
checker (category indicator), not the EA-only CLI.

## Debugging

Use the supplied release symbol files for the exact installed binary.
Windows PDBs are in `symbols/<component>`; Linux .debug files preserve
runtime-relative paths below symbols/. They correspond to the Release build.
Optimized code may inline or remove variables, so stepping can differ from
source statement order.

Attach a compatible debugger to your local simulator process or launch a
short reproduction under it. Set a pending breakpoint in a native module's
callback when the module is loaded later. Verify the module path before
trusting symbol resolution. Avoid switching the MSVC debug CRT for a
packaged Release SDK consumer.

Use Print and supported logger output for diagnostics. Keep logging
bounded (especially in OnTick), and do not write private model inputs or
secrets to public logs.

## Numeric test for an indicator

The candle body tutorial should produce the following independently
invented test values:

| Bar | Open | Close | Expected body |
| --- | ---: | ---: | ---: |
| 0 | 10 | 12 | 2 |
| 1 | 12 | 11 | -1 |
| 2 | 11 | 11 | 0 |

For a bridge-based indicator use a test runtime binding that records the
registered buffer operations, allocates the host-owned number of output
elements using resize, then calls the exported calculate callback with
chronological synthetic bars. Check output through the data operation. Send
another event with the same rates_total and changed last close; assert the
last value updates. Exercise the history reset case and invalid/nonexistent
input values separately.

This is a mock callback test, not a MarketStore or GUI test. An OnCalculate
bridge needs valid event input arrays and a live program_context; do not
call the function using a null host just to bypass setup.

## Source producer tests (when available)

The published standalone SDK can be used without access to the producer
repositories. If you also have the authorized matching producer source
tree, use its CMake/CTest contracts. For the indicator producer, the
release-audit helper operates on the full built library and optional
installed module folder:

```bash
python3 tools/indicator_release_audit.py \
  --build-dir build --installed-dir "$MT5_ROOT/Indicators" \
  --run-ctest --output build/indicator-release-audit.json
```

Run from the indicator producer checkout. The installed-dir option must
point to the directory containing the full expected native module inventory.
It is not a generic tool for auditing arbitrary custom indicator projects.

The native producer has 71 indicator module targets. Its audit distinguishes
ABI, numerical and replay checks from optional external MT5-reference
comparisons. The absence of an MT5 export is not a validation of exact MT5
parity. Visual tests and platform-specific behavior are separate.

## Regression checklist

A useful EA or indicator regression records:

- Compiler/architecture, SDK identity, program checksum and runtime version.
- Inputs, exact symbol/provider identity, calendar, dates and store revision.
- Required history and the first visible data/event.
- Output buffers, trade request/result codes and final state where applicable.
- Cleanup on normal completion, input rejection, failed initialization and
  cancellation.
- Repeatability across fresh initialization and relevant timeframe changes.

Use separate output locations so one failed run cannot appear to have
succeeded because an older report exists. See
[Simulator troubleshooting](../simulator/troubleshooting.md).

## Report a problem

Provide a minimal source example that you are authorized to share, the
compiler diagnostic or sanitized runtime error, the SDK/runtime identity,
configuration and deterministic reproduction instructions. Separate
compilation failure, load failure, missing data, calculated-value
difference and rendering differences. Do not include proprietary models
or unlicensed source in a public issue.
