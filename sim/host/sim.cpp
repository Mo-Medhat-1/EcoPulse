// Runs one sketch on a PC against the mechanism and camera chips of sim/wokwi.
// Usage: sim SCENARIO     (run.py compiles it and runs them all; V=1 prints the serial log)
// It proves the logic only: no torque, current, real sensors or real flash memory.
#include <cstdarg>
#include <functional>
#include <unistd.h>
#include <vector>
#include "Arduino.h"
#include "LiquidCrystal_I2C.h"
#include "Preferences.h"
#include "wokwi-api.h"

void setup();
void loop();
extern "C" void mech_init();
extern "C" void cam_init();
typedef std::function<void()> Action;

// ---------- What the sketch sees ----------
SerialPort Serial{false}, Serial2{true};
std::string screen[2], nvsKey;
std::map<std::string, long> nvs;
bool nvsBroken = false, displayFitted = true;
bool doorOpen = false, metal = false;
int plasticCm = 60, metalCm = 60, itemCm = 35, userCm = 200;   // -1 = sensor is silent
std::map<int, int> pins;
const std::map<int, std::string> WIRES = {
  {25, "SHUT_STEP"}, {26, "SHUT_DIR"}, {27, "TILT_STEP"}, {14, "TILT_DIR"}, {13, "EN"},
  {32, "SW_CLOSED"}, {33, "SW_OPEN"}, {4, "SW_HOME"}, {16, "SW_ENDS"}};

// ---------- Chips ----------
struct Timer { timer_config_t config; uint64_t at, period; bool on; };
std::vector<int> chipPins;
std::map<std::string, int> chipPin;
std::map<int, pin_watch_config_t> watched;
std::vector<Timer> timers;
std::vector<std::string> attrs;
std::map<std::string, int> attr = {{"startLeft", 20}, {"confidence", 93}, {"sees", 1}, {"fault", 0}};
uart_config_t cameraUart;
void motorPower(bool on) { chipPins[chipPin["VMOT"]] = on; }

// ---------- Time, and things that happen during a scenario ----------
struct Quit {};
struct Planned { uint64_t at; Action run; bool done; };
struct Hook { std::string text; Action run; bool repeat; };
uint64_t now = 0, endAt = 60000000;
std::vector<Planned> plan;
std::vector<Hook> hooks;
std::string logText;
uint64_t motorsUs = 0, lightUs = 0;     // for the energy budget, tools/energy_budget.py
int openMoves = 0;                 // cradle steps away from home while the shutter is open

void in(double s, Action f) { plan.push_back({now + (uint64_t)(s * 1e6), f, false}); }
void on(std::string text, Action f) { hooks.push_back({text, f, false}); }      // next time it is logged
void always(std::string text, Action f) { hooks.push_back({text, f, true}); }   // every time
void type(double s, const char *text) { in(s, [=] { for (const char *c = text; *c; c++) Serial.in.push_back(*c); }); }

void advance(uint64_t us) {
  if (!pins[13] && chipPins[chipPin["VMOT"]]) motorsUs += us;   // EN low powers all three motors, moving or not
  if (pins[2]) lightUs += us;
  uint64_t target = now + us;
  for (;;) {
    for (size_t i = 0; i < plan.size(); i++)
      if (!plan[i].done && plan[i].at <= now) { plan[i].done = true; Action f = plan[i].run; f(); }
    int next = -1;
    uint64_t at = target + 1;
    for (size_t i = 0; i < timers.size(); i++)
      if (timers[i].on && timers[i].at < at) { at = timers[i].at; next = i; }
    if (next < 0) break;
    now = max(now, at);
    Timer &t = timers[next];
    if (t.period) t.at += t.period; else t.on = false;
    t.config.callback(t.config.user_data);
  }
  now = target;
  if (now > endAt) throw Quit();
}

void logged(const std::string &line) {
  if (getenv("V")) fprintf(stderr, "%8.2f  %s\n", now / 1e6, line.c_str());
  size_t count = hooks.size();     // hooks added by a hook wait for the next line
  for (size_t i = 0; i < count; i++)
    if (hooks[i].run && line.find(hooks[i].text) != std::string::npos) {
      Action f = hooks[i].run;
      if (!hooks[i].repeat) hooks[i].run = nullptr;
      f();
    }
}
void output(const std::string &s) {
  static std::string line;
  logText += s;
  for (char c : s) if (c == '\n') { std::string l = line; line = ""; logged(l); } else line += c;
}

// ---------- Arduino functions ----------
void SerialPort::printf(const char *format, ...) {
  char b[400];
  va_list a;
  va_start(a, format); vsnprintf(b, sizeof b, format, a); va_end(a);
  output(b);
}
void SerialPort::println(const String &s) { output(s + "\n"); }
void SerialPort::print(const char *s) {
  if (!toCamera) output(s);
  else for (; *s; s++) cameraUart.rx_data(cameraUart.user_data, *s);
}
void pinMode(int, int) {}
void digitalWrite(int p, int v) {
  int before = pins[p];
  pins[p] = v;
  if (!WIRES.count(p)) return;
  int c = chipPin[WIRES.at(p)];
  chipPins[c] = v;
  bool rising = v && !before;
  if (p == 27 && rising && !pins[13] && chipPins[chipPin["SW_CLOSED"]] && !chipPins[chipPin["SW_ENDS"]] &&
      chipPins[chipPin["SW_HOME"]]) openMoves++;
  if (rising && watched.count(c)) watched[c].pin_change(watched[c].user_data, c, 1);
}
int digitalRead(int p) {
  if (p == 17) return doorOpen;
  if (p == 23) return !metal;
  return WIRES.count(p) ? chipPins[chipPin[WIRES.at(p)]] : pins[p];
}
unsigned long pulseIn(int p, int, unsigned long timeoutUs) {
  int cm = p == 34 ? plasticCm : p == 35 ? metalCm : p == 36 ? itemCm : userCm;
  if (cm < 0) { advance(timeoutUs); return 0; }
  advance(cm * 58);
  return cm * 58;
}
void delay(unsigned long ms) { advance(ms * 1000); }
void delayMicroseconds(unsigned us) { advance(us); }
unsigned long millis() { return now / 1000; }

// ---------- Wokwi chip functions ----------
extern "C" {
pin_t pin_init(const char *name, uint32_t mode) {
  chipPins.push_back(mode == INPUT_PULLUP || mode == OUTPUT_HIGH);
  return chipPin[name] = chipPins.size() - 1;
}
void pin_write(pin_t p, uint32_t v) { chipPins[p] = v; }
uint32_t pin_read(pin_t p) { return chipPins[p]; }
bool pin_watch(pin_t p, const pin_watch_config_t *c) { watched[p] = *c; return true; }
uint32_t attr_init(const char *name, uint32_t) { attrs.push_back(name); return attrs.size() - 1; }
uint32_t attr_read(uint32_t a) { return attr[attrs[a]]; }
timer_t timer_init(const timer_config_t *c) { timers.push_back({*c, 0, 0, false}); return timers.size() - 1; }
void timer_start(timer_t t, uint32_t us, bool repeat) {
  timers[t].on = true; timers[t].at = now + us; timers[t].period = repeat ? us : 0;
}
uart_dev_t uart_init(const uart_config_t *c) { cameraUart = *c; return 0; }
bool uart_write(uart_dev_t, uint8_t *d, uint32_t n) { Serial2.in.insert(Serial2.in.end(), d, d + n); return true; }
}

// ---------- Helpers for scenarios ----------
std::vector<std::string> wanted, unwanted;
template <class... T> void want(T... t) { (wanted.push_back(t), ...); }
template <class... T> void never(T... t) { (unwanted.push_back(t), ...); }

void insertItem() { itemCm = 12; }
void oneItem() {                   // the person puts one item in and it falls into the bin
  on("OPEN -> WAIT_ITEM", [] { in(1, insertItem); });
  on("Tipped", [] { in(.2, [] { itemCm = 35; }); });
}
void manyItems() {
  always("OPEN -> WAIT_ITEM", [] { in(1, insertItem); });
  always("Tipped", [] { in(.2, [] { itemCm = 35; }); });
}
void takesItBack() { on("-> RETURN_ITEM", [] { in(5, [] { itemCm = 35; }); }); }
void look(double s, const char *top, const char *bottom) {   // the display must show this in s seconds
  in(s, [=] {
    bool ok = screen[0].rfind(top, 0) == 0 && screen[1].rfind(bottom, 0) == 0;
    Serial.println(String((ok ? "SCREEN OK " : "SCREEN WRONG ") + screen[0] + "|" + screen[1]));
  });
  never("SCREEN WRONG");
}
// A power cut: this program starts again from zero with only the saved memory and the log.
const char *programPath;
void powerCut() {
  std::string memory;
  for (auto &v : nvs) memory += v.first + " " + std::to_string(v.second) + " ";
  setenv("SIM_NVS", memory.c_str(), 1);
  setenv("SIM_LOG", logText.c_str(), 1);
  execl(programPath, programPath, "after_power_cut", (char *)nullptr);
  _exit(3);
}

#include "scenarios.h"

int main(int argc, char **argv) {
  std::string name = argc > 1 ? argv[1] : "";
  programPath = argv[0];
  if (!scenarios.count(name)) { for (auto &s : scenarios) if (s.first != "after_power_cut") puts(s.first.c_str()); return 0; }
  scenarios.at(name)();
  mech_init();
  cam_init();
  motorPower(true);
  try { setup(); for (;;) { loop(); advance(200); } } catch (Quit) {}
  std::string why;
  for (auto &w : wanted) if (logText.find(w) == std::string::npos) why += " missing: " + w;
  for (auto &w : unwanted) if (logText.find(w) != std::string::npos) why += " unexpected: " + w;
  if (getenv("V")) fprintf(stderr, "motors powered %.1f s, light on %.1f s\n", motorsUs / 1e6, lightUs / 1e6);
  if (openMoves) why += " cradle moved with the shutter open";
  printf("%s%s\n", why.empty() ? "PASS" : "FAIL", why.c_str());
  return !why.empty();
}
