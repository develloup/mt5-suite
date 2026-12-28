# Research from Python

<!-- release-review-required -->

> **Draft:** Review against the latest published stable release before publication.

The CLI is the simplest way to save reproducible query definitions
and execution results. Python programs can also use the research
package directly inside the installed environment. The following
examples use the v1.1.0 package interfaces and the
[synthetic tutorial workspace](workflow.md).

## Execute an MRQL query

Use the default object registry with its semantic analyzer.
A data provider retrieves the requested candle frame; the executor
returns an ordinary dictionary.

```python
from pathlib import Path

from mt5_trading_research.data import (
    CommonPyProjectCandleProvider,
    ProjectCandleRequest,
)
from mt5_trading_research.language import SemanticAnalyzer, parse_mrql
from mt5_trading_research.language.executor import execute_query
from mt5_trading_research.objects import default_registry

analyzer = SemanticAnalyzer(default_registry())
query = parse_mrql(Path("ranges.mrql").read_text(encoding="utf-8"), analyzer)
ctx = query.context
provider = CommonPyProjectCandleProvider(
    store_dir=Path("ResearchStore"),
    source=ctx.source,
    revision=ctx.store_revision,
    calendar_mode=ctx.calendar_mode,
    timezone=ctx.timezone,
    fixed_offset_seconds=ctx.fixed_offset_seconds,
    boundary_dir=ctx.boundary_dir,
)
frame = provider.load(
    ProjectCandleRequest(ctx.symbol, ctx.timeframe, ctx.start, ctx.end)
)
result = execute_query(query, frame, analyzer)
print(result["events"], result["metrics"])
print("resolved revision:", provider.resolved_revision)
```

The executor expects a frame with time, bid_open, bid_high, bid_low
and bid_close columns. It rejects duplicate timestamps and null or
non-finite OHLC values. The data provider applies the requested
market, revision and calendar. Supplying your own frame directly
makes you responsible for all those data-selection constraints.
The low-level executor does not append the CLI query hash or data
provenance; record those separately for reproducible outputs.

## Classic research API

The classic engine takes a ResearchQuery and creates a MarketProfile.
The example uses the same store provider to load candles, then
writes the classic result directory.

```python
from mt5_trading_research import ResearchQuery
from mt5_trading_research.core import ResearchEngine
from mt5_trading_research.data import (
    CommonPyProjectCandleProvider,
    ProjectCandleRequest,
)
from mt5_trading_research.reporting.writer import write_profile

query = ResearchQuery.from_path("classic.json")
provider = CommonPyProjectCandleProvider(
    store_dir="ResearchStore", source="synthetic"
)
frame = provider.load(
    ProjectCandleRequest(query.symbol, query.timeframe, query.start, query.end)
)
profile = ResearchEngine().run_frame(query, frame)
path = write_profile(profile, "classic-python-result")
print(path)
```

The frame-based method assumes the caller has already selected
the correct market and interval. The engine can also load compatible
candle files through its file-based run method.

## Choosing an integration

| Interface | Use |
| --- | --- |
| `parse_mrql`, `read_query`, `write_query` | Typed SELECT definitions and JSON-v2 interchange. |
| `execute_query`, capability and explanation functions | Declarative execution and inspection. |
| `ResearchQuery`, `ResearchEngine`, `MarketProfile` | Classic profiles and typed research modes. |
| `CommonPyProjectCandleProvider` | MarketStore candle access. |
| `StudyMatrix.from_path(...).resolve()` | Resolve classic case/symbol definitions before running studies. |

These interfaces describe this release, not a promise that internal
Python implementation details remain unchanged in later versions.
For external automation prefer the documented CLI and explicit result
contracts when direct in-process access is unnecessary.
