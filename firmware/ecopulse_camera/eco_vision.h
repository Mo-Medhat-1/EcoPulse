// The recognition itself, free of camera and Arduino code, so ml/cpp/run.cpp can run the very same
// lines on a computer: shrink the picture, run the model, decide.
#pragma once
#include <math.h>
#include <stdint.h>
#include "ecopulse_model.h"
#include "tensorflow/lite/micro/micro_interpreter.h"
#include "tensorflow/lite/micro/micro_mutable_op_resolver.h"
#include "tensorflow/lite/schema/schema_generated.h"

struct EcoResult { int best; float confidence; bool accepted; };

class EcoVision {
 public:
  // arena must stay allocated and be aligned to 16 bytes. False = the model cannot run here.
  bool begin(uint8_t *arena, size_t arenaBytes) {
    const tflite::Model *model = tflite::GetModel(eco_model_tflite);
    if (!arena || model->version() != TFLITE_SCHEMA_VERSION) return false;
    static tflite::MicroMutableOpResolver<6> ops;
    if (ops.AddConv2D() != kTfLiteOk || ops.AddDepthwiseConv2D() != kTfLiteOk || ops.AddAdd() != kTfLiteOk ||
        ops.AddMean() != kTfLiteOk || ops.AddFullyConnected() != kTfLiteOk ||
        ops.AddSoftmax() != kTfLiteOk) return false;
    static tflite::MicroInterpreter runner(model, ops, arena, arenaBytes);
    if (runner.AllocateTensors() != kTfLiteOk) return false;
    TfLiteTensor *in = runner.input(0), *out = runner.output(0);
    if (in->type != kTfLiteInt8 || in->bytes != ECO_MODEL_SIDE * ECO_MODEL_SIDE * 3 ||
        out->type != kTfLiteInt8 || out->bytes != ECO_MODEL_CLASSES) return false;
    for (int v = 0; v < 256; v++) {   // 0..255 -> -1..1 -> int8, as in training
      long q = lroundf((v / 127.5f - 1.0f) / in->params.scale) + in->params.zero_point;
      table[v] = q < -128 ? -128 : q > 127 ? 127 : q;
    }
    interpreter = &runner;
    return true;
  }
  bool ready() const { return interpreter != nullptr; }
  size_t arenaUsed() const { return interpreter ? interpreter->arena_used_bytes() : 0; }

  // Squeezes the whole R,G,B picture into the square input. Each input pixel is the average
  // of the area it covers, the same as the training pictures.
  void load(const uint8_t *rgb, int w, int h) {
    int8_t *in = interpreter->input(0)->data.int8;
    const int N = ECO_MODEL_SIDE;     // areas are counted in 1/N of a source pixel
    for (int y = 0; y < N; y++) {
      const int y0 = y * h, y1 = y0 + h;
      for (int x = 0; x < N; x++) {
        const int x0 = x * w, x1 = x0 + w;
        uint32_t sum[3] = {0, 0, 0};
        for (int sy = y0 / N; sy * N < y1; sy++) {
          const uint32_t wy = lower(y1, (sy + 1) * N) - higher(y0, sy * N);
          for (int sx = x0 / N; sx * N < x1; sx++) {
            const uint32_t area = wy * (lower(x1, (sx + 1) * N) - higher(x0, sx * N));
            const uint8_t *p = rgb + 3 * (sy * w + sx);
            for (int c = 0; c < 3; c++) sum[c] += area * p[c];
          }
        }
        const uint32_t all = (uint32_t)w * h;
        for (int c = 0; c < 3; c++) *in++ = table[(sum[c] + all / 2) / all];
      }
    }
  }

  bool run(EcoResult &r) {
    r = {ECO_EMPTY, 0, false};
    if (interpreter->Invoke() != kTfLiteOk) return false;
    const TfLiteTensor *out = interpreter->output(0);
    int best = 0;
    for (int k = 1; k < ECO_MODEL_CLASSES; k++)
      if (out->data.int8[k] > out->data.int8[best]) best = k;
    r.best = best;
    r.confidence = (out->data.int8[best] - out->params.zero_point) * out->params.scale;
    r.accepted = (best == ECO_PLASTIC && r.confidence >= ECO_MIN_CONF_PLASTIC) ||
                 (best == ECO_METAL && r.confidence >= ECO_MIN_CONF_METAL);
    return true;
  }
  const int8_t *output() const { return interpreter->output(0)->data.int8; }

 private:
  static int lower(int a, int b) { return a < b ? a : b; }
  static int higher(int a, int b) { return a > b ? a : b; }
  tflite::MicroInterpreter *interpreter = nullptr;
  int8_t table[256];
};
