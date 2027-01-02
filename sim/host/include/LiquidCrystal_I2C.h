#pragma once
#include <string>
extern std::string screen[2];
struct LiquidCrystal_I2C {
  int row = 0;
  LiquidCrystal_I2C(int, int, int) {}
  void init() {}
  void backlight() {}
  void setCursor(int, int r) { row = r; }
  void print(const char *s) { screen[row] = s; }
};
