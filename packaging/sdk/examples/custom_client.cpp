#include <mt5/inference/runtime_api.h>
#include <string_view>
int main() {
    const auto* api=mt5_inference_get_api();
    if (!api || api->abi_version!=MT5_INFERENCE_ABI_VERSION ||
        std::string_view(mt5_inference_model_family())!="EXAMPLE") return 1;
    Mt5InferenceCreateConfig config{sizeof(config),MT5_INFERENCE_ABI_VERSION,MT5_INFERENCE_FLAG_PREDICTION_ONLY};
    const auto handle=api->create(&config);
    if (!handle) return 2;
    Mt5ModelConfig model{sizeof(model),"example",nullptr,1};
    const float feature=0.25f;
    Mt5InferenceInput input{};input.struct_size=sizeof(input);input.features=&feature;input.feature_count=1;
    Mt5InferenceOutput output{};output.struct_size=sizeof(output);
    const bool success=api->load_model(handle,&model)==MT5_INFERENCE_STATUS_OK &&
        api->process(handle,&input,&output)==MT5_INFERENCE_STATUS_OK &&
        output.model_output_count==1 && output.model_output[0]==feature &&
        output.command.action==MT5_TRADING_ACTION_NONE;
    api->destroy(handle);
    return success?0:3;
}
