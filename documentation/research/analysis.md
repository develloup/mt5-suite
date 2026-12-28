# Post-analysis and label integrity

<!-- release-review-required -->

> **Draft:** Review against the latest published stable release before publication.

The classic research CLI can analyze existing compatible hypothesis
profiles. These commands do not execute MRQL queries. Their input
directory is a previous classic result containing the required
profile/event artifacts, not a study definition or raw tick archive.

## Segment analysis

| Command | Purpose |
| --- | --- |
| `analyze-segments` | Summarize and rank available event segments. |
| `validate-segments` | Evaluate segment-level validation statistics. |
| `analyze-execution` | Fixed-horizon net expectancy and barrier reach diagnostics. |
| `compare-direction-retracement` | Compare BUY/SELL impulse direction and retracement segments. |

Example invocation forms (replace `hypothesis-result` and the
horizon with an existing compatible hypothesis run; these are not
commands for the synthetic discovery profile):

```bash
mt5-research analyze-segments --input ./hypothesis-result --horizon 30m
mt5-research validate-segments --input ./hypothesis-result --horizon 30m
mt5-research analyze-execution --input ./hypothesis-result \
  --horizon 30m --cost-bp 1 --top 15
mt5-research compare-direction-retracement --input ./hypothesis-result \
  --horizon 30m --cost-bp 1
```

The segment commands accept `--min-samples` to override default
discovery thresholds. The execution and direction comparisons
accept a round-trip spread/slippage assumption in basis points
(default 1 bp). Execution analysis accepts `--top` (default 15).
These assumptions are sensitivity inputs, not measured broker costs.
Barrier reach observations do not establish which barrier was
hit first when the underlying observations lack event order.

Outputs in the input directory include segment-summary and
segment-ranking JSON, segment-validation-summary and
segment-validation-ranking JSON, execution-summary and
execution-ranking JSON, direction-retracement-comparison JSON,
and the corresponding readable reports. Preserve the original
hypothesis run and choose separate copies if comparing assumptions:
derived reports may overwrite earlier analyses.

## Audit existing ML labels

`audit-ml-labels` inspects an existing compatible dataset collection
and fold metadata, together with the original signal CSV without
future labels. This is a label diagnostic, not dataset creation
or model training. The following invocation form assumes the
files were created separately by your own compatible research workflow:

```bash
mt5-research audit-ml-labels --dataset-dir ./dataset \
  --signals ./signals.csv --output ./label-audit \
  --symbol TESTFX --horizon 30m --suspect-utc-hours 21 22 --max-events 28
```

| Option | Meaning |
| --- | --- |
| `--dataset-dir` | Existing collection directory including metadata and fold files. |
| `--signals` | Original compatible signals CSV. |
| `--output` | Separate audit output directory. |
| `--store-dir` and `--source` | Optional independent MarketStore comparison input; specify both. |
| `--revision` | Optional revision for store comparison. |
| `--symbol` | Symbol for store comparison (default EURGBP). |
| `--horizon` | One of 15m, 30m, 1h (default 30m). |
| `--suspect-utc-hours` | One or more UTC hour filters (default 21 and 22). |
| `--max-events` | Maximum selected events for the detailed checks (default 28). |

The audit writes `event_checks.csv` and `report.json`. Inspect
metadata hashes and diagnostic records to identify alignment and
label issues. An audit is not proof of model quality or of the
absence of all forms of leakage. Revisit timestamp semantics,
training/test boundaries, and missing-data policy if a discrepancy
is found. Real datasets, signal files and models are not part of
the released research documentation.
