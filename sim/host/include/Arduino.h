// The few Arduino functions the sketches use, for running them on a PC. Time is simulated.
#pragma once
#include <algorithm>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <deque>
#include <string>
using std::max;
using std::min;
#define LOW 0
#define HIGH 1
#define INPUT 0
#define OUTPUT 1
#define INPUT_PULLUP 2
#define SERIAL_8N1 0

struct String : std::string {
  String() {}
  String(const char *s) : std::string(s) {}
  String(const std::string &s) : std::string(s) {}
  void trim() {
    while (size() && isspace(back())) pop_back();
    while (size() && isspace(front())) erase(0, 1);
  }
  int indexOf(char c) const { auto p = find(c); return p == npos ? -1 : (int)p; }
  String substring(int from) const { return substr(from); }
  float toFloat() const { return atof(c_str()); }
  bool startsWith(const char *s) const { return rfind(s, 0) == 0; }
};

struct SerialPort {
  bool toCamera;
  std::deque<char> in;
  void begin(int, int = 0, int = 0, int = 0) {}
  int available() { return in.size(); }
  int read() { char c = in.front(); in.pop_front(); return c; }
  void printf(const char *format, ...) __attribute__((format(printf, 2, 3)));
  void println(const String &s = "");
  void print(const char *s);
};
extern SerialPort Serial, Serial2;

void pinMode(int pin, int mode);
void digitalWrite(int pin, int value);
int digitalRead(int pin);
unsigned long pulseIn(int pin, int value, unsigned long timeoutUs);
void delay(unsigned long ms);
void delayMicroseconds(unsigned us);
unsigned long millis();
inline void yield() {}
