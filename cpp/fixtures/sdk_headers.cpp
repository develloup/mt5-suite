// Compile-only SDK check. In particular, test the Windows-first include order.
#if defined(_WIN32)
#ifndef NOMINMAX
#define NOMINMAX
#endif
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#include <windows.h>
#endif

#include <mt5sim/mql5/constants.hpp>
#include <mt5sim/mql5/chart.hpp>
#include <mt5sim/mql5/types.hpp>
#include <type_traits>

static_assert(std::is_same_v<decltype(CP_ACP), const std::uint32_t>);
static_assert(CP_ACP == 0 && CP_UTF8 == 65001);
static_assert(sizeof(uint) == 4 && sizeof(ulong) == 8);
static_assert(sizeof(MqlTick{}.flags) == 4);
static_assert(sizeof(MqlTradeResult{}.retcode) == 4);
static_assert(OBJ_BITMAP == OBJ_CHART + 1);

#if defined(OBJ_BITMAP)
#error Windows OBJ_BITMAP macro must not replace the MQL5 enum value
#endif
