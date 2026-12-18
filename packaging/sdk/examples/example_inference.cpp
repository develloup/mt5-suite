// Teaching example: own inference library with a distinct filename.
// It echoes a single feature; it never creates an order or loads a real model.
#include <mt5/inference/runtime_api.h>
#include <new>
#include <string_view>
namespace {
struct State { bool ready{}; };
Mt5InferenceHandle create(const Mt5InferenceCreateConfig* config) {
    if (!config || config->struct_size<sizeof(*config) || config->abi_version!=MT5_INFERENCE_ABI_VERSION)
        return nullptr;
    return new(std::nothrow) State{};
}
Mt5InferenceStatus load(Mt5InferenceHandle handle,const Mt5ModelConfig* config) {
    if (!handle || !config || config->struct_size<sizeof(*config) ||
        !config->model_path || std::string_view(config->model_path)!="example" ||
        config->expected_feature_count!=1) return MT5_INFERENCE_STATUS_INVALID_ARGUMENT;
    static_cast<State*>(handle)->ready=true;
    return MT5_INFERENCE_STATUS_OK;
}
Mt5InferenceStatus process(Mt5InferenceHandle handle,const Mt5InferenceInput* input,Mt5InferenceOutput* output) {
    if (!handle || !input || !output || input->struct_size<sizeof(*input) ||
        output->struct_size<sizeof(*output)) return MT5_INFERENCE_STATUS_INVALID_ARGUMENT;
    *output={};
    output->struct_size=sizeof(*output);
    if (!static_cast<State*>(handle)->ready) return output->status=MT5_INFERENCE_STATUS_MODEL_NOT_LOADED;
    if (!input->features || input->feature_count!=1) return output->status=MT5_INFERENCE_STATUS_FEATURE_COUNT_MISMATCH;
    output->model_output_count=1;
    output->model_output[0]=input->features[0];
    output->command.action=MT5_TRADING_ACTION_NONE;
    return output->status=MT5_INFERENCE_STATUS_OK;
}
void destroy(Mt5InferenceHandle handle) { delete static_cast<State*>(handle); }
constexpr Mt5InferenceApi api{MT5_INFERENCE_ABI_VERSION,create,load,process,destroy};
}
extern "C" MT5_INFERENCE_EXPORT const Mt5InferenceApi* mt5_inference_get_api() { return &api; }
extern "C" MT5_INFERENCE_EXPORT const char* mt5_inference_model_family() { return "EXAMPLE"; }
extern "C" MT5_INFERENCE_EXPORT Mt5InferenceStatus mt5_inference_set_policy(Mt5InferenceHandle,const Mt5InferencePolicyConfig*) {
    return MT5_INFERENCE_STATUS_INVALID_ARGUMENT;
}
extern "C" MT5_INFERENCE_EXPORT const char* mt5_inference_feature_name(Mt5InferenceHandle handle,std::uint32_t index) {
    return handle && static_cast<State*>(handle)->ready && index==0 ? "example_feature" : nullptr;
}
extern "C" MT5_INFERENCE_EXPORT const Mt5InferenceCandleApi* mt5_inference_get_candle_api() { return nullptr; }
