#include <mt5sim/mql5/common.hpp>
#include <mt5sim/mql5/standard_library.hpp>
#include <type_traits>
#include <mt5trading/common/project_paths.hpp>
#include <mt5/inference/runtime_api.h>
#include <mt5sim/mql5/runtime_api.hpp>
#include <filesystem>
#include <stdexcept>
#include <string_view>

int main() {
    static_assert(MT5SIM_RUNTIME_API_VERSION >= 38);
    static_assert(std::is_same_v<decltype(FileReadLong(0)), std::int64_t>);
    Mt5SimRuntimeApi runtime{};
    runtime.mql_info_integer=[](void*,ENUM_MQL_INFO_INTEGER p)->std::int64_t{return p==MQL_TESTER?1:0;};
    runtime.set_last_error=[](void*,int){};
    mt5sim::mql5::set_runtime(&runtime);
    if (SocketCreate()!=INVALID_HANDLE) throw std::runtime_error("Installed SDK network bridge failed");
    mt5sim::mql5::set_runtime(nullptr);
    const auto* api = mt5_inference_get_api();
    if (!api || api->abi_version != MT5_INFERENCE_ABI_VERSION)
        throw std::runtime_error("Installed inference ABI mismatch");
#ifdef EXPECTED_INFERENCE_FAMILY
    if (std::string_view(mt5_inference_model_family()) != EXPECTED_INFERENCE_FAMILY)
        throw std::runtime_error("Installed inference backend mismatch");
#endif
    mt5trading::common::ProjectPaths paths{std::filesystem::current_path()};
    if (paths.root().empty()) throw std::runtime_error("Shared Common call failed");
}
