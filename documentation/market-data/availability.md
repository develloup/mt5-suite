# Data availability and coverage

<!-- release-review-required -->

> **Draft:** Review against the latest published stable release before publication.

An availability policy tells the downloader which whole UTC dates are
expected for a provider and instrument. It controls acquisition and makes
coverage reports more meaningful; it is not the broker's candle calendar
and cannot create synthetic ticks or empty store partitions.

## States and precedence

| State | Meaning |
| --- | --- |
| Data | Actual registered native file exists for that day. |
| Confirmed empty | A successful provider interaction recorded an empty coverage result. |
| Missing | Day is expected but no valid registered data or empty coverage exists. |
| Closed | An uncovered whole UTC day is excluded by a closure rule. |
| Unavailable | An uncovered date is outside the configured availability bounds. |

Actual coverage takes precedence over policy classifications. An existing
valid file is not deleted or retroactively treated as closed merely because
a new rule is added. A policy decision does not itself produce a coverage
row. Unregistered files are not overwritten automatically; investigate
the local coverage/file mismatch.

All dates and bounds are inclusive UTC calendar dates, not partial local
market sessions. A Sunday evening session, for example, prevents that
entire day from being classified as closed.

```mermaid
flowchart TD
    Day["Requested UTC day"] --> Actual{"Existing data or confirmed empty?"}
    Actual -->|Yes| Preserve["Report actual coverage"]
    Actual -->|No| Bounds{"Inside effective availability bounds?"}
    Bounds -->|No| Unavailable["Unavailable"]
    Bounds -->|Yes| Rule{"Instrument / group / default decision"}
    Rule -->|Closed| Closed["Closed"]
    Rule -->|Open or no closure| Missing["Expected / missing"]
```

Bounds override open/closed decisions. For each endpoint, an instrument
setting overrides groups, which override defaults. Calendar decisions use
the same priority. An explicit open exception can override a closure from
the same priority profile or a lower-priority profile. Contradictory group
bounds or conflicting effective group decisions are rejected rather than
silently choosing one.

## Policy files

The normal loader looks in the native Dukascopy root, not the MarketStore
directory.

| File | Role |
| --- | --- |
| `availability.jsonnet` | Preferred base policy. |
| `availability.json` | Alternative JSON base policy. |
| `availability.local.json` | Local GUI/managed override. |

The base file defines provider, optional defaults and groups, and
instrument-specific profiles. Jsonnet is evaluated in memory using the
packaged Python binding. A failed parse, validation or group-conflict check
is an error. When both base formats exist, JSON is not a silent fallback
for malformed Jsonnet.

Independent illustrative JSON policy, **not an authoritative provider
calendar**:

```json
{
  "schema_version": 1,
  "provider": "dukascopy",
  "groups": {
    "example_forex": {
      "symbols": ["EURUSD"],
      "closed": [
        {
          "weekdays": ["saturday"],
          "reason": "Illustrative whole-UTC-day closure"
        }
      ]
    }
  },
  "instruments": {
    "EURUSD": {
      "available_from": "2025-01-01"
    }
  }
}
```

The artificial starting date above demonstrates a bound; it is **not**
a claim about the first available EURUSD history. Adapt the configuration
only after reviewing relevant availability and verified full-day closures.
Do not place this example into a production archive without that review.

## Rule reference

| Profile field | Meaning |
| --- | --- |
| `available_from`, `available_to` | Inclusive UTC bounds on uncovered date requests. |
| `closed` | Array of closure rules. |
| `open` | Array of exceptions declaring dates open. |
| `groups.<name>.symbols` | Instruments associated with an availability profile. |

Each rule accepts an optional reason and exactly one of the following
date selectors:

| Selector | Example |
| --- | --- |
| Single date | `{"date":"2025-01-01"}` |
| Inclusive range | `{"from":"2025-07-01","to":"2025-07-03"}` |
| Weekdays | `{"weekdays":["saturday"]}` |
| Fixed annual date | `{"annual_date":"12-25"}` |
| Supported movable holiday | `{"holiday":"good_friday"}` |

Weekday, annual and holiday rules may be restricted using from/to bounds.
The supported movable holiday identifiers are `good_friday`,
`easter_monday`, `ascension_day` and `whit_monday`. Their presence in the
language is not evidence that the actual provider is closed on those days.

Do not blanket-exclude all weekends, public holidays or local exchange
sessions across instruments. Validate the correct entire UTC dates.

## GUI editor

Open **Availability → Manage rules and calendar…** in Data Manager.

1. Select the defaults, group or instrument profile.
2. Inspect or change availability bounds and open/closed rules.
3. Open **Calendar preview** and select an instrument and month.
4. Review the effective decision, winning profile, reason and actual coverage.
5. Validate all configured instruments for the intended interval.
6. Save the changes to the local overlay.

A supplied local profile replaces the complete corresponding base profile
(including rule lists and membership), not individual nested fields. A null
group or instrument value removes that base profile. An absent profile
inherits the base. Restore base removes the override; it does not overwrite
the source Jsonnet/JSON file.

The effective configuration is shared with the CLI. Explicit
`--availability-file` bypasses the default base plus local overlay,
and `--ignore-availability` bypasses both.

## CLI validation and dry-run

Validate a file or the effective policy without downloading:

```bash
mt5-download-dukascopy-ticks --output "$MT5_ROOT/Dukascopy" \
  --instrument EURUSD --from 2025-07-01 --to 2025-07-31 \
  --validate-availability
mt5-update-dukascopy-ticks --root-dir "$MT5_ROOT/Dukascopy" \
  --symbols EURUSD --from 2025-07-01 --to 2025-07-31 --dry-run
mt5-status-dukascopy-ticks --root-dir "$MT5_ROOT/Dukascopy" \
  --symbols EURUSD --from 2025-07-01 --to 2025-07-31
```

The dry-run reports expected daily requests, not the number of hourly
HTTP requests. It does not create data or contact the provider.

## Audit closed dates

If a configured closure is suspected to be wrong, explicitly audit
uncovered policy-closed days:

```bash
mt5-update-dukascopy-ticks --root-dir "$MT5_ROOT/Dukascopy" \
  --symbols EURUSD --from 2025-07-01 --to 2025-07-31 \
  --update-closed --dry-run
```

Only after reviewing the plan, run without `--dry-run` if you intend to
request those dates. This mode skips regular expected days and dates
outside availability bounds. Existing data are preserved and can be
reported as rule mismatches.

A valid nonempty result on a supposed closed date is stored normally and
identified as a rule mismatch. Valid successful empty results on such
dates can be committed as confirmed empty coverage, without writing a
Parquet file. Request failures and invalid output cannot confirm emptiness.
The rule is not edited automatically.

A previously confirmed empty day remains covered even if the rule changes.
Do not erase coverage merely to obtain a different report; investigate
the provider response and intended recovery first.

Availability determines acquisition. MarketStore conversion consumes the
actual source data and does not invent partitions for excluded dates.
