#pragma once
extern bool displayFitted;
struct TwoWire {
  int address = 0;
  void begin(int, int) {}
  void beginTransmission(int a) { address = a; }
  int endTransmission() { return address == 0x27 && displayFitted ? 0 : 2; }
};
static TwoWire Wire;
