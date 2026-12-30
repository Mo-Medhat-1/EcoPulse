#!/bin/bash
# Builds WORK/eco_run: the camera's eco_vision.h with Espressif's TFLite Micro 1.3.5, the release inside esp32
# core 3.3.5, for this computer. The convolution kernels are the ESP-NN ones the camera uses, in their plain C form
# (the ESP32-S3 assembly cannot run here), but they ask for the working memory the ESP32-S3 version asks for.
# Usage: ml/cpp/build.sh WORK FOLDER_WITH_ecopulse_model.h
set -e
here=$(cd "$(dirname "$0")" && pwd); work=$(cd "$1" && pwd); model=$(cd "$2" && pwd); T=$work/etm-1.3.5
[ -d "$T" ] || git clone -q --depth 1 -b v1.3.5 https://github.com/espressif/esp-tflite-micro "$T" 2>/dev/null
N=$work/esp-nn-1.1.2
[ -d "$N" ] || git clone -q --depth 1 -b v1.1.2 https://github.com/espressif/esp-nn "$N" 2>/dev/null
# 32-bit like the ESP32 when the compiler can (apt install g++-multilib): the memory figure is then close
m=; echo 'int main(){}' | g++ -m32 -x c++ - -o /dev/null -include cstdio 2>/dev/null && m="-m32 -msse2 -mfpmath=sse"
f="$m -std=c++17 -fno-exceptions -fno-rtti -O2 -w -DTF_LITE_STATIC_MEMORY -I$T"
for i in flatbuffers/include gemmlowp ruy kissfft; do f="$f -I$T/third_party/$i"; done
f="$f -DESP_NN -DCONFIG_NN_ANSI_C=1 -I$N/include -I$N/src/common -I$work/obj/stub"
if [ ! -f "$work/libtflm.a" ]; then
  rm -rf "$work/obj"; mkdir -p "$work/obj/stub"
  echo 'static inline long long esp_timer_get_time() { return 0; }' > "$work/obj/stub/esp_timer.h"
  k=tensorflow/lite/micro/kernels         # only the kernels the resolver in eco_vision.h names, and what they share
  (cd "$T" && { find tensorflow -name '*.cc' | grep -vE '/esp/|esp_nn|test|/python/|mock_|/kernels/'
     find tensorflow/lite/kernels -name '*.cc'
     ls $k/{conv,depthwise_conv,add,reduce,fully_connected,softmax}_common.cc $k/reduce.cc $k/kernel_*.cc
     ls $k/esp_nn/{conv,depthwise_conv,add,fully_connected,softmax}.cc; } | sort -u) |
    xargs -P "$(nproc)" -I{} sh -c 'o=$(echo {} | tr / _); g++ '"$f"' -include "'"$here"'/s3_memory.h" -c "'"$T"'/{}" -o "'"$work"'/obj/$o.o"'
  { echo '#include <stdint.h>'; echo '#include "esp_nn_defs.h"'; echo 'extern "C" {'
    for c in conv_esp32s3 depthwise_conv_s8_esp32s3; do
      sed -n '/^int esp_nn_get_.*scratch_size_esp32s3/,/^}/p' "$N/src/convolution/esp_nn_$c.c"; done; echo '}'; } > "$work/obj/s3.cc"
  g++ $f -c "$work/obj/s3.cc" -o "$work/obj/s3.o"
  for c in $(find "$N/src" -name '*_ansi.c'); do   # plain C, so not with the C++ flags
    gcc $m -O2 -w -I"$N/include" -I"$N/src/common" -c "$c" -o "$work/obj/nn_$(basename "$c").o"; done
  ar rcs "$work/libtflm.a" "$work"/obj/*.o
fi
mkdir -p "$work/obj"
cp "$here/../../firmware/ecopulse_camera/eco_vision.h" "$work/obj/"      # beside the header under test
cp "$model/ecopulse_model.h" "$work/obj/"
g++ $f -I"$work/obj" "$here/run.cpp" "$work/libtflm.a" -o "$work/eco_run"
