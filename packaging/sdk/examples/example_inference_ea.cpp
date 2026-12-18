// Demonstrate the simulator-managed native dependency, without placing orders.
#include <mt5sim/program_api.h>
#include <mt5sim/program_dependencies_api.h>
#include <mt5/inference/runtime_api.h>
#ifdef _WIN32
#include <windows.h>
#else
#include <dlfcn.h>
#endif
namespace {
#ifdef _WIN32
constexpr const char* library="mt5_inference.dll";
#else
constexpr const char* library="libmt5_inference.so";
#endif
const char* name() { return "MarketForge inference ABI example"; }
const char* version() { return "1"; }
void runtime(const Mt5SimRuntimeApi*) {}
int32_t init() {
    using GetApi=const Mt5InferenceApi* (*)();
#ifdef _WIN32
    const auto module=GetModuleHandleA(library);
    const auto get_api=module?reinterpret_cast<GetApi>(GetProcAddress(module,"mt5_inference_get_api")):nullptr;
#else
    const auto get_api=reinterpret_cast<GetApi>(dlsym(RTLD_DEFAULT,"mt5_inference_get_api"));
#endif
    const auto* api=get_api?get_api():nullptr;
    return api && api->abi_version==MT5_INFERENCE_ABI_VERSION ? 0 : 1;
}
void deinit(int32_t) {}
void tick() {}
constexpr Mt5SimProgramDependency dependencies[]={{library,1}};
constexpr Mt5SimProgramDependenciesApi dependency_api{MT5SIM_PROGRAM_DEPENDENCIES_API_VERSION,1,dependencies};
}
extern "C" MT5SIM_PROGRAM_EXPORT const Mt5SimProgramDependenciesApi* mt5sim_get_program_dependencies_api() {
    return &dependency_api;
}
extern "C" MT5SIM_PROGRAM_EXPORT const Mt5SimProgramApi* mt5sim_get_program_api() {
    static const Mt5SimProgramApi api{
        .runtime_api_version=MT5SIM_RUNTIME_API_VERSION,.name=name,.version=version,
        .set_runtime=runtime,.on_init=init,.on_deinit=deinit,.on_tick=tick,
        .program_type=MT5SIM_PROGRAM_EXPERT_ADVISOR
    };
    return &api;
}
