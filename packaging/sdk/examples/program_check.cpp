// Load a packaged module through the installed public Program API, without
// a producer checkout or a simulator-internal structure definition.
#if defined(_WIN32)
#include <windows.h>
#else
#include <dlfcn.h>
#endif
#include <mt5sim/program_api.h>
#include <filesystem>
#include <iostream>
#include <string_view>

int main(int argc, char** argv)
{
    if (argc != 3 || (std::string_view(argv[2]) != "ea" &&
                      std::string_view(argv[2]) != "indicator"))
        return 2;
    const auto path = std::filesystem::absolute(argv[1]);
    const bool indicator = std::string_view(argv[2]) == "indicator";
#if defined(_WIN32)
    const auto handle = LoadLibraryExW(path.c_str(), nullptr, LOAD_WITH_ALTERED_SEARCH_PATH);
    if (!handle) {
        std::cerr << "LoadLibrary failed: " << GetLastError() << '\n';
        return 1;
    }
    const auto get_api = reinterpret_cast<Mt5SimGetProgramApiFn>(
        GetProcAddress(handle, "mt5sim_get_program_api"));
#else
    const auto handle = dlopen(path.c_str(), RTLD_NOW | RTLD_LOCAL);
    if (!handle) {
        std::cerr << "dlopen failed: " << dlerror() << '\n';
        return 1;
    }
    const auto get_api = reinterpret_cast<Mt5SimGetProgramApiFn>(
        dlsym(handle, "mt5sim_get_program_api"));
#endif
    const auto* api = get_api ? get_api() : nullptr;
    const auto type = indicator ? MT5SIM_PROGRAM_INDICATOR : MT5SIM_PROGRAM_EXPERT_ADVISOR;
    bool ok = true;
    const auto fail = [&](const char* reason) {
        std::cerr << reason << ": " << path << '\n';
        ok = false;
    };
    if (!get_api) {
        fail("Missing exported symbol: mt5sim_get_program_api");
    } else if (!api) {
        fail("Program API returned nullptr");
    } else if (api->runtime_api_version != MT5SIM_RUNTIME_API_VERSION) {
        std::cerr << "Runtime ABI mismatch: expected " << MT5SIM_RUNTIME_API_VERSION
                  << ", received " << api->runtime_api_version << '\n';
        ok = false;
    } else {
        if (api->program_type != type) {
            std::cerr << "Program type mismatch: expected " << type
                      << ", received " << api->program_type << '\n';
            ok = false;
        }
        if (!api->set_runtime) fail("Missing required callback: set_runtime");
        if (!api->on_init) fail("Missing required callback: on_init");
        if (!api->on_deinit) fail("Missing required callback: on_deinit");
        if (indicator) {
            if (!api->on_calculate && !api->on_calculate_v40)
                fail("Missing required callback: on_calculate or on_calculate_v40");
        } else if (!api->on_tick) {
            fail("Missing required callback: on_tick");
        }
    }
    if (ok && indicator) {
        const Mt5SimIndicatorBar bars[]={{.close=1.5},{.close=2.5}};
        double values[2]{};
        Mt5SimIndicatorBufferView view{values,2};
        if (!api->on_calculate)
            fail("Missing example indicator callback: on_calculate");
        else if (api->on_calculate(bars,2,0,&view,1)!=2 ||
                 values[0]!=1.5 || values[1]!=2.5)
            fail("Example indicator calculation mismatch");
    }
    if (!ok)
        std::cerr << "Program API / ABI / event contract mismatch: " << path << '\n';
#if defined(_WIN32)
    FreeLibrary(handle);
#else
    dlclose(handle);
#endif
    return ok ? 0 : 1;
}
