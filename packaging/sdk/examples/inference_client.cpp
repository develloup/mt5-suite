#include <mt5/inference/runtime_api.h>
#include <mt5trading/common/project_paths.hpp>
#include <algorithm>
#include <cctype>
#include <filesystem>
#include <iostream>
#include <string>
int main() {
    const auto* api=mt5_inference_get_api();
    if (!api || api->abi_version!=MT5_INFERENCE_ABI_VERSION) return 1;
    std::string family=mt5_inference_model_family();
    std::transform(family.begin(),family.end(),family.begin(),
        [](unsigned char ch){return static_cast<char>(std::tolower(ch));});
    mt5trading::common::ProjectPaths paths{std::filesystem::current_path()};
    if (paths.root().empty() || family!=EXPECTED_FAMILY) return 2;
    std::cout << family << '\n';
}
