// Minimal EA. No orders are placed.
#include <mt5sim/program_api.h>
#include <mt5sim/mql5/runtime.hpp>
namespace {
const char* name() { return "MarketForge example EA"; }
const char* version() { return "1"; }
void runtime(const Mt5SimRuntimeApi* api) { mt5sim::mql5::set_runtime(api); }
int32_t init() { return 0; }
void deinit(int32_t) {}
void tick() {}
}
extern "C" MT5SIM_PROGRAM_EXPORT const Mt5SimProgramApi* mt5sim_get_program_api() {
    static const Mt5SimProgramApi api{
        .runtime_api_version=MT5SIM_RUNTIME_API_VERSION, .name=name, .version=version,
        .set_runtime=runtime, .on_init=init, .on_deinit=deinit, .on_tick=tick,
        .program_type=MT5SIM_PROGRAM_EXPERT_ADVISOR
    };
    return &api;
}
