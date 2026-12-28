# Chart, objects and indicators

<!-- release-review-required -->

> **Draft:** Review against the latest published stable release before publication.

The graphical simulator displays market history and runtime chart updates.
It supports native chart programs, indicator panes and a subset of MT5-style
chart operations. Chart rendering is distinct from the logic that evaluates
a trade or indicator.

## Display and navigation

Right-click the chart to access the display menu.

| Option | Use |
| --- | --- |
| Bar chart / Candlestick / Line chart | Change representation of the visible series. |
| Timeframe | Select a supported minute, hour, day, week or month period. |
| Show grid | Toggle background grid. |
| Volume / Tick volume | Choose available volume display. Missing source volume is not real volume. |
| Auto scroll | Follow the latest displayed observation. |
| Trade history | Display available simulated trade marks. |
| Properties… | Configure chart appearance. |

Chart Properties contains General, Show and Colors tabs. These expose chart
type, scale, auto-scroll, ticker, OHLC, period separators, grid, object
descriptions, volume display, trade history and color schemes. Property
changes affect visualization rather than the underlying stored quotes.

Scroll and zoom to review earlier observations; return to auto-scroll
when following a running replay. After a test use the analysis controls
Chart start, Previous trade, Select trade, Next trade and Chart end to
locate trade events in the associated chart.

## Add chart objects

The **Insert** menu and Chart tools toolbar select supported drawing tools.
Use the active tool on the chart; the crosshair can be toggled. Available
tools include vertical and horizontal lines, trend line, equidistant
channel, Fibonacci retracement, text and additional arrow/price labels.
Some objects need multiple anchor points.

Objects are visual chart annotations. In particular Buy/Sell arrow tools
do not submit market orders. A program can separately create supported
objects using the runtime's chart-object API.

## Native indicators

1. Confirm the Indicators directory in Environment.
2. Open Experts → Indicators and filter by name.
3. Open an available Market Watch chart at a historical date.
4. Drag a native Indicator onto the intended chart or subwindow. The native
   module must be inside the configured Indicators or bundled directory;
   the same library cannot be attached twice to the chart.
5. Review the properties dialog for supported inputs, colors, levels, scale
   and visibility settings.
6. Play the market to observe updates as new ticks arrive.

Right-click an indicator or its pane for properties and removal options.
Depending on the selected object, the GUI shows labels such as
**Eigenschaften von …**, **Indikator löschen** and
**Indikatorfenster löschen**. Removing a window can remove its associated
indicator plots; review the target before removing it.

To run an indicator as a bounded tester program instead, choose Indicator
in Overview and select the compatible module in Settings. It is not an EA.
The headless CLI cannot run a stand-alone indicator directly, although a
compatible EA can use runtime indicator APIs.

## Read the plotted values correctly

- Completed candles are historical observations for completed intervals.
- The current candle is formed from observations delivered so far.
- Indicator timeframes can differ from the chart timeframe.
- An indicator may need considerable history before producing a valid
  output. An empty buffer or chart segment is not zero.
- An indicator's warm-up, calculation and plot support depend on the
  actual module and runtime APIs it uses.

The runtime and GUI implement chart/indicator integration, not universal
parity with MetaTrader's built-in indicators or every imported custom
indicator. Compare the same provider, candle boundaries, settings and
history before treating discrepancies as calculation errors.

A compatible program must declare the right native program type; loading
an indicator file through the EA-only CLI will not create its chart.
See [Native programs](programs.md) and the [SDK chapter](../sdk/index.md).

## Separate chart and tester lifecycles

Do not attach indicators or start a Market Watch chart while the Strategy
Tester has an active run. Stop the test first. If a chart program is active
during Market Watch replay, use its own pause/stop controls. This prevents
mistaking a displayed chart change for a change to an already-running
bounded simulation.
