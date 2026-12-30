// Makes the ESP-NN kernels, built here in plain C, ask for as much memory as on the ESP32-S3.
#pragma once
#include <stdint.h>
extern "C" {
#include "esp_nn.h"
int esp_nn_get_conv_scratch_size_esp32s3(const data_dims_t *, const data_dims_t *, const data_dims_t *, const conv_params_t *);
int esp_nn_get_depthwise_conv_scratch_size_esp32s3(const data_dims_t *, const data_dims_t *, const data_dims_t *, const dw_conv_params_t *);
}
#undef esp_nn_get_conv_scratch_size
#undef esp_nn_get_depthwise_conv_scratch_size
#define esp_nn_get_conv_scratch_size esp_nn_get_conv_scratch_size_esp32s3
#define esp_nn_get_depthwise_conv_scratch_size esp_nn_get_depthwise_conv_scratch_size_esp32s3
