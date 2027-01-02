// Reads W, H (int32) and W*H*3 bytes per picture from stdin, prints the 4 raw outputs, best class, accepted.
#include <cstdio>
#include <vector>
#include "eco_vision.h"

int main() {
  static EcoVision v;
  alignas(16) static uint8_t arena[512 * 1024];   // more than the camera has: check.py compares
  if (!v.begin(arena, sizeof arena)) { printf("model did not start\n"); return 1; }
  fprintf(stderr, "%zu\n", v.arenaUsed());
  int32_t s[2];
  while (fread(s, 4, 2, stdin) == 2) {
    std::vector<uint8_t> p(s[0] * s[1] * 3);
    if (fread(p.data(), 1, p.size(), stdin) != p.size()) return 1;
    v.load(p.data(), s[0], s[1]);
    EcoResult r;
    if (!v.run(r)) return 1;
    const int8_t *o = v.output();
    printf("%d %d %d %d %d %d %.4f\n", o[0], o[1], o[2], o[3], r.best, r.accepted, r.confidence);
  }
}
