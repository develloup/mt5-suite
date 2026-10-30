#include <mt5trading/common/project_paths.hpp>
#include <mt5/inference/runtime_api.h>
#include <mt5sim/mql5/runtime_api.hpp>
#include <filesystem>
#include <stdexcept>

int main() {
    static_assert(MT5SIM_RUNTIME_API_VERSION >= 37);
    const auto* api = mt5_inference_get_api();
    if (!api || api->abi_version != MT5_INFERENCE_ABI_VERSION)
        throw std::runtime_error("Installed inference ABI mismatch");
    mt5trading::common::ProjectPaths paths{std::filesystem::current_path()};
    if (paths.root().empty()) throw std::runtime_error("Shared Common call failed");
}
