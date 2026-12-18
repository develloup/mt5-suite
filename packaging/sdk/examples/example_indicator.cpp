// One output buffer containing the closing prices.
#include <mt5sim/program_api.h>
namespace {
const char* name() { return "MarketForge example Close"; }
const char* version() { return "1"; }
void runtime(const Mt5SimRuntimeApi*) {}
int32_t init() { return 0; }
void deinit(int32_t) {}
int32_t calculate(const Mt5SimIndicatorBar* bars, uint32_t count, int32_t,
                  Mt5SimIndicatorBufferView* buffers, uint32_t size) {
    if (!bars || !buffers || size < 1 || !buffers[0].data || buffers[0].element_count < count)
        return 0;
    for (uint32_t i=0; i<count; ++i) buffers[0].data[i]=bars[i].close;
    return static_cast<int32_t>(count);
}
constexpr Mt5SimIndicatorBufferInfo buffers[]={{"Close", MT5SIM_INDICATOR_BUFFER_DATA}};
constexpr Mt5SimIndicatorPlotInfo plots[]={{"Close", MT5SIM_DRAW_LINE,0,1,0,1,1,{0x2980b9},1}};
}
extern "C" MT5SIM_PROGRAM_EXPORT const Mt5SimIndicatorDescriptor mt5sim_indicator_descriptor{
    MT5SIM_INDICATOR_CHART_WINDOW,1,buffers,1,plots
};
extern "C" MT5SIM_PROGRAM_EXPORT const Mt5SimProgramApi* mt5sim_get_program_api() {
    static const Mt5SimProgramApi api{
        .runtime_api_version=MT5SIM_RUNTIME_API_VERSION,.name=name,.version=version,
        .set_runtime=runtime,.on_init=init,.on_deinit=deinit,.program_type=MT5SIM_PROGRAM_INDICATOR,
        .on_calculate=calculate
    };
    return &api;
}
