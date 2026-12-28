# HistData, MetaTrader 5 and SEC data

<!-- release-review-required -->

> **Draft:** Review against the latest published stable release before publication.

The Suite includes acquisition tools in addition to the Dukascopy GUI
workflow. These tools operate on different input types and require their
own provider access and normalization.

## HistData monthly archive

The HistData commands acquire original Generic ASCII tick ZIP files by
instrument and calendar month. The raw archive preserves the upstream ZIPs;
the downloader checks that the ZIP is readable and contains CSV data.
An existing historical monthly archive is normally reused. Recent-month
checks are controlled separately.

Example from Bash:

```bash
mt5-download-histdata-ticks --instrument EURUSD \
  --from 2025-07-01 --to 2025-07-31 \
  --root-dir "$MT5_ROOT/HistData" --dry-run
```

Execute without `--dry-run` after inspecting the plan.

```bash
mt5-update-histdata-ticks --symbols EURUSD \
  --from 2025-07-01 --to 2025-07-31 \
  --root-dir "$MT5_ROOT/HistData"
mt5-status-histdata-ticks --symbols EURUSD \
  --root-dir "$MT5_ROOT/HistData"
```

| Option | Function |
| --- | --- |
| `--instrument` or `--symbols` | One symbol or a list of symbols. |
| `--from`, `--to` | Select the months intersecting the inclusive interval; not a day-level partial ZIP. |
| `--current-month-interval-hours` | Limit repeated checks of the current month (default 24 hours). |
| `--request-delay` | Delay between requests (default 0.5 seconds). |
| `--force` | Explicitly request data again rather than relying on normal incremental reuse. |
| `--dry-run` | Plan requests without fetching ZIP payloads. |

A failure to obtain an upstream download token does not establish that
an instrument has no history. Check access and provider availability rather
than manufacturing an empty data file.

HistData-specific dependencies and authorized provider access are needed.
The optional provider requirements are defined by the Common package
metadata; the presence of the CLI does not guarantee every optional
dependency is installed.

**Import boundary:** monthly ZIPs are not the registered daily tick input
accepted by MarketStore. First use an appropriate adapter to extract the
observations, establish their source timestamp convention, normalize to UTC,
validate prices and partition by symbol/year/UTC day. The v1.1.0 indexed
converter does not provide direct ZIP normalization. Preserve the original
archives and use a separate normalized root.

## MetaTrader 5 tick acquisition

The MetaTrader-specific command uses the optional MetaTrader5 Python
integration and a terminal/account environment with access to the intended
instrument history. Confirm the broker's exact symbol and history limits.
This requires a compatible provider environment; the standalone C++
simulator is not the MetaTrader terminal and cannot substitute for that
connection.

The CLI requests whole calendar years. A request can acquire a large amount
of data; choose a bounded instrument/year selection first.

From a compatible provider environment, for example in Windows cmd.exe:

```bat
mt5-download-mt5-ticks ^
  --symbols EURUSD ^
  --start-year 2025 --end-year 2025 ^
  --out-dir "%MT5_ROOT%\MetaTrader"
```

The downloader writes native CSV files under the requested output root,
organized by symbol and year-specific filename. They are not inserted into
MarketStore by this command.

The raw timestamp and terminal/server time interpretation must be verified
against the source terminal. Normalize timestamps to UTC before creating
registered daily input files, keeping original MetaTrader exports separate.
Choose a source identity such as `mt5` for the normalized archive and avoid
mixing its observations with another provider for the same series.

To preserve actual MetaTrader candle alignment rather than assuming a fixed
server offset, use the [bar-boundary export](calendar.md) in a compatible
provider environment.

## SEC EDGAR research data

The Common package also exposes separate tools for acquiring public filing
material and building a point-in-time research cache. SEC filings are not
price ticks or candle series. They do not belong inside MarketStore.

| Tool | Purpose |
| --- | --- |
| `mt5-sec-edgar-probe` | Inspect submissions, filings and optional XBRL facts or documents for a ticker/CIK. |
| `mt5-download-sec` | Download and cache filing data, inspect local status and view information visible as of a time. |

Network access requires an identifying User-Agent. Set `SEC_USER_AGENT`
to your own genuine application and contact information, following the data
provider's access requirements. Do not use another person's identity.

For a small neutral example, using a common public ticker solely to
demonstrate the interface:

```bash
mt5-sec-edgar-probe AAPL --form 10-K --limit 2
mt5-download-sec --instrument AAPL \
  --from 2025-01-01 --to 2025-12-31 --output "$MT5_ROOT/SEC" \
  --form 10-K --no-company-facts
mt5-download-sec --instrument AAPL --status --output "$MT5_ROOT/SEC"
```

The last command checks the local cache without network access. The output
root contains the SEC cache, including `sec.sqlite3`, not a MarketStore
catalog. Where using `--as-of`, provide an ISO-8601 datetime that includes
a timezone offset. Use the recorded filing/availability time rather than
assuming a report's financial period end was the time it became known.

See [Research](../research/index.md) for downstream research concepts. The
provider's current access restrictions and supported network availability
must be respected; use the command's help for request configuration.
