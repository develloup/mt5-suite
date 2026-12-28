# Trading and account APIs

<!-- release-review-required -->

> **Draft:** Review against the latest published stable release before publication.

The SDK provides both terminal-style trade structures/functions and
higher-level trade classes. These submit simulated requests within the
runtime. This chapter describes an API workflow; it does not prescribe a
strategy, instrument selection or trade size.

## Query state

| Header | Examples |
| --- | --- |
| `mql5/account.hpp` | AccountInfoDouble/Integer/String |
| `mql5/symbol.hpp` | SymbolInfo*, SymbolInfoTick |
| `mql5/position.hpp` | PositionsTotal, PositionSelect, PositionGet* |
| `mql5/trade.hpp` | OrdersTotal, OrderGet*, OrderSend, OrderCheck, HistorySelect, History* |
| `Trade/Trade.hpp` | CTrade class |
| `Trade/AccountInfo.hpp`, `Trade/PositionInfo.hpp` | Account and position classes |

The code below reads account properties while the runtime is bound:

```cpp
#include <mt5sim/mql5/account.hpp>
#include <mt5sim/mql5/common.hpp>
#include <mt5sim/mql5/position.hpp>

void log_account() {
    Print("Balance=", AccountInfoDouble(ACCOUNT_BALANCE),
          " Equity=", AccountInfoDouble(ACCOUNT_EQUITY),
          " positions=", PositionsTotal());
}
```

Current account properties depend on the configured deposit, margin mode,
symbol specifications, current quotes, costs and runtime execution state.
Do not assume the synthetic defaults are broker-specific contracts.

## Request lifecycle

For your own already-defined EA logic, use the relevant request type and
fill its MqlTradeRequest fields. Initialize the structure; it includes
fields such as action, symbol, volume, price, order type, filling policy,
stops and related tickets. Which fields are required depends on the action.

```mermaid
flowchart TD
    A["Read current quote and account"] --> B["Construct request"]
    B --> C["Optional OrderCheck"]
    C --> D["OrderSend or supported async request"]
    D --> E["Inspect Boolean and trade result retcode"]
    E --> F["Observe transaction/history or rejection"]
```

A true Boolean from OrderSend does not by itself prove a filled position.
Read the result retcode and actual order/deal identities. For async requests
the subsequent transaction history matters. Use the SDK's return codes
and result structures rather than comparing arbitrary magic numbers.

For a nonexecuting validation example, a caller can pass a request it has
already constructed into the following helper:

```cpp
#include <mt5sim/mql5/trade.hpp>
#include <mt5sim/mql5/common.hpp>

bool inspect_request(const MqlTradeRequest& request) {
    MqlTradeCheckResult result{};
    ResetLastError();
    const bool ok = OrderCheck(request, result);
    Print("OrderCheck ok=", ok, " retcode=", result.retcode,
          " error=", GetLastError());
    return ok;
}
```

This helper submits no trade. Its Boolean result reports the check call;
the caller must still inspect the check retcode. It is not a guarantee
that any later execution succeeds.

CTrade provides helpers for supported market, pending and position
operations and exposes request/result fields. Set appropriate metadata
(such as magic and execution configuration) according to your program.
Do not bypass actual volume/price/permission validation or confuse a
price offset with a number of points.

## Interpret identifiers and history

Orders, deals and positions have separate identities. Select the relevant
object before reading properties from the terminal-style selection API;
check that the selection succeeded. In hedging mode more than one
position for a symbol can exist, so symbol-based selection alone may not
be the desired ticket.

Use supported HistorySelect or HistorySelectByPosition operations to
establish an inspection window, then iterate available historical orders
and deals through the corresponding ticket/property accessors. Use the
correct datetime unit and calendar. A balance transaction is not an EA
market entry.

Supported tested workflows include netting position increase/reversal/
partial close, pending-order fill/cancel/expiration and correlation of
trade transactions to durable history. Execution can differ from a broker's
actual fill model, liquidity, swap and fee rules. See
[Account and trading model](../simulator/trading.md).

## Tests for a trading module

- Test accepted and rejected requests with known quote/account state.
- Compare requested versus executed price and volume and result retcodes.
- Validate order-to-deal and position identities, not only trade count.
- Test partial closing and account-mode differences relevant to your logic.
- Distinguish EA-requested exits from stop triggers and end-of-test closure.
- Verify fees, margin and realized/unrealized values with controlled data.

Use no-trade diagnostics first, and compare a controlled reference run
before interpreting profit metrics.
