# Native indicator catalog

<!-- release-review-required -->

> **Draft:** Review against the latest published stable release before publication.

The native indicator producer provides 71 module build targets. The inventory
below uses the actual output filenames declared by the v1.1.0 source; add
.so on Linux or .dll on Windows. The installer selection and configured
Indicators directories determine which of these libraries are available in
your local GUI. The source grouping is not a guarantee of how every GUI
navigator groups installed modules.

These are compiled program modules, not the built-in handle constructors
or Standard Library wrapper headers. Browse the local **Experts → Indicators**
navigator for the actual installed selection. For a full producer source
distribution use the included CMake project rather than building from
the displayed filenames alone. The export source tree can use MetaQuotes
in place of the producer Examples folder.

## Module filenames

| Source group | Native module basename |
| --- | --- |
| Examples | `Accelerator` |
| Examples | `AD` |
| Examples | `ADX` |
| Examples | `ADXW` |
| Examples | `Alligator` |
| Examples | `AMA` |
| Examples | `ASI` |
| Examples | `ATR` |
| Examples | `Awesome_Oscillator` |
| Examples | `BB` |
| Examples | `Bears` |
| Examples | `Bulls` |
| Examples | `BW-ZoneTrade` |
| Examples | `CCI` |
| Examples | `CHO` |
| Examples | `CHV` |
| Examples | `ColorBars` |
| Examples | `ColorCandlesDaily` |
| Examples | `ColorLine` |
| Examples | `Custom Moving Average` |
| Examples | `DEMA` |
| Examples | `DeMarker` |
| Examples | `DPO` |
| Examples | `Envelopes` |
| Examples | `Force_Index` |
| Examples | `Fractals` |
| Examples | `FrAMA` |
| Examples | `Gator` |
| Examples | `Gator_2` |
| Examples | `Heiken_Ashi` |
| Examples | `Ichimoku` |
| Examples | `MACD` |
| Examples | `MarketFacilitationIndex` |
| Examples | `MFI` |
| Examples | `MI` |
| Examples | `Momentum` |
| Examples | `OBV` |
| Examples | `OsMA` |
| Examples | `ParabolicSAR` |
| Examples | `Price_Channel` |
| Examples | `PVT` |
| Examples | `ROC` |
| Examples | `RSI` |
| Examples | `RVI` |
| Examples | `StdDev` |
| Examples | `Stochastic` |
| Examples | `TEMA` |
| Examples | `TRIX` |
| Examples | `Ultimate_Oscillator` |
| Examples | `VIDYA` |
| Examples | `Volumes` |
| Examples | `VROC` |
| Examples | `W_AD` |
| Examples | `WPR` |
| Examples | `ZigZag` |
| Examples | `ZigzagColor` |
| Free Indicators | `Camarilla Channel` |
| Free Indicators | `DeMark Channel` |
| Free Indicators | `Donchian Channel` |
| Free Indicators | `Fibonacci Channel` |
| Free Indicators | `Keltner Channel` |
| Free Indicators | `MarketProfile` |
| Free Indicators | `MarketProfile Canvas` |
| Free Indicators | `MurreyMath Channel` |
| Free Indicators | `NRTR Channel` |
| Free Indicators | `Parabolic Channel` |
| Free Indicators | `Pivot Channel` |
| Free Indicators | `Woodie Channel` |
| Panels / Canvas | `ChartPanel` |
| Panels / Canvas | `FlameChart` |
| Panels / Canvas | `SimplePanel` |

## Validation scope

The producer release audit distinguishes module inventory and ABI checks,
numerical contracts for selected modules, replay checks, visual review and
external MT5-reference comparison. The inventory is not an assertion of
exact parity of all 71 indicators. For canvas and panel modules also verify
chart event, object and rendering behavior in the supported frontend.

To author your own module, see [Indicator development](indicator-development.md).
For use from an EA, see [Indicator consumption](indicator-handles.md),
including its platform-specific custom-module resolution boundary.
