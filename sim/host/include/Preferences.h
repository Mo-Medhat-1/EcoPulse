// The board's permanent memory. It survives the simulated power cut.
#pragma once
#include <cstring>
#include <map>
#include <string>
extern std::map<std::string, long> nvs;
extern std::string nvsKey;
extern bool nvsBroken;             // saving a number fails

struct Preferences {
  bool begin(const char *, bool) { return true; }
  long getLong(const char *k, long d) { return nvs.count(k) ? nvs[k] : d; }
  void putLong(const char *k, long v) { nvs[k] = v; }
  uint32_t getUInt(const char *k, uint32_t d) { return getLong(k, d); }
  size_t putUInt(const char *k, uint32_t v) { if (nvsBroken) return 0; nvs[k] = v; return 4; }
  uint16_t getUShort(const char *k, uint16_t d) { return getLong(k, d); }
  size_t getBytesLength(const char *) { return nvsKey.size(); }
  size_t getBytes(const char *, void *out, size_t n) {
    memcpy(out, nvsKey.data(), std::min(n, nvsKey.size()));
    return nvsKey.size();
  }
};
