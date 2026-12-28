# Sequence models

Sequence models receive windows of feature observations rather
than isolated rows. Common-Py can build the windows and train
PyTorch sequence models; this is separate from the C++ backend
used during native inference.

## Build sequences

Use the preprocessed files from the tutorial. Save as `sequence.yaml`:

```yaml
sequence:
  length: 4
  stride: 1
  target_offset: 0
  require_contiguous_time: true
```

```bash
mt5-build-sequences --train prepared/train.csv \
  --validation prepared/validation.csv --test prepared/test.csv \
  --config sequence.yaml --feature-columns last_change smooth_price \
  --target-column next_change --expected-time-delta 1min \
  --output-dir sequences
```

| Parameter | Meaning |
| --- | --- |
| `length` | Number of rows per input window, at least 2. |
| `stride` | Number of rows between successive window starts, at least 1. |
| `target_offset` | Nonnegative offset from the last input row to the target row. |
| `require_contiguous_time` | Check internal timestamp spacing, false by default. |
| `--expected-time-delta` | Expected cadence for contiguous-time checks. |

The builder prepares each split independently. It sorts timestamps
and rejects duplicates. The output window time is the last input
row timestamp, while its target comes from last row plus target_offset.
A zero offset is appropriate when the label on that final candle
already describes a future outcome. Offsetting a forward label
again would extend the forecast horizon.

Contiguous-time validation rejects invalid windows rather than
silently interpolating gaps. The offset may extend beyond the input
window; verify label availability and split purging separately.

The files `sequences/train.npz`, `validation.npz` and `test.npz`
contain the feature array X with shape (N, length, features), y
with N targets, integer UTC millisecond window times, and metadata
with feature order, target, sequence length and stride.
For the tutorial the expected sample counts are 52, 55 and 55.

## Train a sequence model

The PyTorch sequence trainer expects a nested model mapping:
`trainer.factory` must be `trainer.pytorch_sequence`.
The runtime model factory choices are:

| Model factory | Network family |
| --- | --- |
| `pytorch.lstm` | LSTM |
| `pytorch.gru` | GRU |
| `pytorch.cnn1d` | 1D convolution |
| `pytorch.tcn` | Temporal convolution |
| `pytorch.transformer_encoder` | Transformer encoder |

Save the following independent test configuration as
`sequence-train.yaml`:

```yaml
task:
  type: regression
  target: next_change
trainer:
  factory: trainer.pytorch_sequence
  params:
    model:
      factory: pytorch.lstm
      params:
        hidden_size: 4
        num_layers: 1
    epochs: 2
    batch_size: 8
    learning_rate: 0.001
    device: cpu
metrics: [mae, rmse]
```

```bash
mt5-train-sequence-model --train sequences/train.npz \
  --validation sequences/validation.npz --config sequence-train.yaml \
  --output-dir sequence-demo
```

In addition to model-specific parameters the trainer accepts
epochs, batch_size, learning_rate, weight_decay, device,
num_workers and pin_memory. The training task identifies the
target, type and optional class count; sequence metadata supplies
the ordered inputs. The output includes model.pt,
metadata.json and metrics.json and describes the trained sequence
architecture.

The standalone sequence trainer uses the older artifact layout
too. `mt5-predict-sequence-model` requires a compatible canonical
`pytorch_sequence` artifact and an NPZ with matching sequence
and feature contract. The standalone NPZ inputs in this example
are already preprocessed; do not apply the same fitted scaling twice.
See [artifact compatibility](export.md). The sequence example is
not proof that all PyTorch sequence architectures are supported
by native C++ inference.
