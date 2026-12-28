# Chunked and streaming execution

Large feature and label calculations may benefit from opt-in
chunk execution. This is not a universal streaming engine:
different operations may still materialize the complete dataset.

## Context windows

For finite historical calculations, each compute window needs
sufficient preceding rows. For future labels, it needs following
rows. Context rows are used for calculation but only the core
rows of the window are emitted.

    context before | core output | context after
         inputs    |  emit once  |    inputs

Results must preserve timestamps and row alignment. A short
lookback cannot generally reproduce a recursive indicator such
as an EMA, whose state depends on all earlier samples.

## Audit before chunking

In the tutorial's return feature stage, add this explicit
configuration alongside the feature convenience block:

```text
config: {
    chunk_audit: {rows: 12, lookback_rows: 1, lookahead_rows: 0}
}
```

For the two-bar future label use `lookback_rows: 0` and
`lookahead_rows: 2` instead. The audit evaluates the full-frame
reference and compares core windows. It checks declared context
on the selected dataset; it does not prove equivalence for all
possible inputs.

## Enable chunk execution

Once tested, replace the audit with:

```text
config: {
    chunk_execution: {
        rows: 12
        lookback_rows: 1
        lookahead_rows: 0
        input_mode: frame
        output_mode: frame
        verify_full: true
    }
}
```

The values are deliberately small for the 60-row tutorial.
Choose context independently for each operation. Do not set both
`chunk_audit` and `chunk_execution` in the same stage.

| Setting | Meaning |
| --- | --- |
| `rows` | Positive number of core rows per compute window |
| `lookback_rows` | Additional preceding context |
| `lookahead_rows` | Additional following context |
| `input_mode` | Frame or supported cached stream |
| `output_mode` | Frame or stream |
| `verify_full` | Compare with full-frame calculation |

Full verification itself can allocate a complete reference frame.
Do not use it as evidence of a strict memory limit.

## Streaming handoff

The supported streaming path uses chunked tabular artifacts,
durable persistence, and cached artifact references. Stream
output is initially a one-shot iterable; persistence makes
successfully committed chunks replayable.

For `dataset.build`, `streaming_dataset: true` enables
the strict positional streaming join. This requires compatible
chunk partitions and matching unique UTC timestamps across the
three inputs. Turning on streaming for unrelated frames is not
sufficient; a generic timestamp merge across arbitrary chunk
layouts is not provided.

Streaming windows can read entire physical chunks even when the
requested compute window is smaller. There is no strict RSS
limit associated with the `rows` setting.

## Known limits

- Stage input reading and later splitting can still materialize full frames.
- Recursive or stateful calculations need their own state protocol.
- Feature-dependent labels and SEC joins require compatible input handling.
- Not every trainer supports incremental fitting; a configured
  input budget may be checked after an input has been materialized.
- Verification, decompression and cache serialization contribute
  to memory usage.

Start with baseline full-frame results and compare values,
timestamps, missing-value masks and dtypes across chunk boundaries.
Only then evaluate actual wall time and process memory.
