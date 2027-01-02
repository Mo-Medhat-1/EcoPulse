/*
  EcoPulse - main controller (ESP32-WROOM-32, 38 pins). Arduino C++.
  Board in Arduino IDE: "ESP32 Dev Module". Library: LiquidCrystal I2C.
  Pins follow electrical/EcoPulse-full-circuit.pdf. Never run on real hardware.
  Every value marked ASSUMED must be measured or confirmed on the machine.

  The same file runs in Wokwi (sim/wokwi/sketch.ino is a copy). There:
    DRV8825 -> A4988 (both are 1/8 step with pins 1,1,0 = high,high,low)
    ESP32-S3-CAM -> "camera" chip; cam, belt, switches -> "mechanism" chip

  Upload ecopulse_test first and pass every check, then upload this file.
  Never connect USB while the 5 V wire feeds the board.
  Points: a signed 10-digit code on the display, see docs/points-code-spec.md.
  ecopulse_provision writes the secret key once. Without it the codes are TEST codes.
  Serial commands (115200): s = status, r = reset after a fault, z = clear counters,
    k <machine> <counter> <plastic> <metal> = code made with the public TEST key
*/
#include <Wire.h>
#include <LiquidCrystal_I2C.h>
#include <Preferences.h>
#include <psa/crypto.h>

// ---------- Pins (docs/spec.md) ----------
const int PIN_SHUT_STEP = 25, PIN_SHUT_DIR = 26;
const int PIN_TILT_STEP = 27, PIN_TILT_DIR = 14;  // two drivers in parallel
const int PIN_EN = 13;                            // all drivers, active LOW
const int PIN_SW_CLOSED = 32, PIN_SW_OPEN = 33;   // NO to GND: LOW = reached
const int PIN_SW_HOME = 4;                        // NO to GND: LOW = centred
const int PIN_SW_ENDS = 16;   // two NC in series: HIGH = at an end OR wire cut
const int PIN_DOORS = 17;     // 4 doors in series (left, right, battery, back): LOW = all closed.
                              // A second switch on each door cuts the motor 12 V itself
const int PIN_TRIG_BINS = 18, PIN_TRIG_ITEM = 19; // 18 also fires the user sensor (JSN-SR04T)
const int PIN_ECHO_PLASTIC = 34, PIN_ECHO_METAL = 35;
const int PIN_ECHO_ITEM = 36, PIN_ECHO_USER = 39;
const int PIN_METAL = 23;                         // 3 sensors in parallel via PC817: LOW = metal
const int PIN_CAM_TX = 5, PIN_CAM_RX = 15;        // Raspberry Pi 5, or the camera board without a Pi
const int PIN_LED = 2;
const int PIN_SDA = 21, PIN_SCL = 22;

// ---------- Motion ----------
const long MICROSTEPS = 8;                        // ASSUMED: not in the spec
const long STEPS_REV = 200 * MICROSTEPS;
const long SHUT_90 = STEPS_REV / 4;               // direct drive, 90 deg
const long TILT_75 = STEPS_REV * 3 * 75 / 360;    // 20T:60T belt, 75 deg
const long TILT_10 = STEPS_REV * 3 * 10 / 360;
const int DIR_LEFT = LOW, DIR_RIGHT = HIGH;       // ASSUMED: check on the machine
const int DIR_OPEN = HIGH, DIR_CLOSE = LOW;       // ASSUMED: check on the machine
const unsigned SHUT_SLOW_US = 3000, SHUT_FAST_US = 1500;
const unsigned TILT_SLOW_US = 2500, TILT_FAST_US = 1100;
const long RAMP_STEPS = 120;

// ---------- Thresholds, all ASSUMED ----------
const int USER_CM = 60;            // someone is standing in front. The JSN-SR04T is blind below about 20-25 cm
const int ITEM_CM = 25;            // below this an item is in the cradle
const int BIN_FULL_CM = 12;        // sensor to top of the pile
const float CAM_MIN_CONF = 0.70;
const unsigned long ITEM_WAIT_MS = 15000;
const unsigned long ITEM_STABLE_MS = 1000;
const unsigned long ITEM_GONE_MS = 15000;  // long, so you can move the slider
const unsigned long TAKE_BACK_MS = 30000;
const unsigned long CAM_TIMEOUT_MS = 2000;  // CAD: no answer in 2 s = give the item back
const unsigned long DUMP_HOLD_MS = 800;
const int CLOSE_TRIES = 3;

// ---------- Points session (docs/points-code-spec.md), times ASSUMED ----------
const unsigned long USER_GONE_MS = 10000;     // nobody in front for this long ends the session
const unsigned long SESSION_IDLE_MS = 60000;  // no item for this long ends it too
const unsigned long CODE_HOLD_MS = 30000;     // the last code stays on the display after the end
const int SESSION_MAX_ITEMS = 20;             // the server searches up to this many

enum State { ST_BOOT, ST_IDLE, ST_OPEN, ST_WAIT_ITEM, ST_CLOSE, ST_IDENTIFY,
             ST_DUMP, ST_CENTRE, ST_RETURN_ITEM, ST_DOOR, ST_FAULT };
const char *STATE_NAME[] = {"BOOT", "IDLE", "OPEN", "WAIT_ITEM", "CLOSE", "IDENTIFY",
                            "DUMP", "CENTRE", "RETURN_ITEM", "DOOR_OPEN", "FAULT"};
enum Move { MV_OK, MV_NOT_REACHED, MV_DOOR };
enum Item { IT_UNKNOWN, IT_PLASTIC, IT_METAL };

LiquidCrystal_I2C *lcd = nullptr;  // stays null when no display is fitted
Preferences store;                 // counters survive a power cut
State state = ST_BOOT;
String faultText;
bool fullPlastic = false, fullMetal = false;
bool waitUserLeaves = false;
unsigned long lastBinCheck = 0;
long countPlastic = 0, countMetal = 0, countReturned = 0;

uint8_t machineKey[32];            // from NVS, or the public test key
uint16_t machineId = 0;            // 0 = test machine, the server never accepts it
uint32_t sessionCounter = 0;       // 0 = this session has no code
int sessionPlastic = 0, sessionMetal = 0;
bool sessionOpen = false;
bool sessionFull = false;          // ended at the item limit: keep its code up before opening again
char codeText[12] = "";            // "12345 67890" while a code may be shown, else empty
unsigned long lastUserSeen = 0, lastItemAt = 0, sessionEnd = 0;

// ---------- Small helpers ----------
bool isLow(int pin) {              // 3 equal reads: ignores contact bounce spikes
  for (int i = 0; i < 3; i++) {
    if (digitalRead(pin) != LOW) return false;
    delayMicroseconds(20);
  }
  return true;
}
bool isHigh(int pin) {
  for (int i = 0; i < 3; i++) {
    if (digitalRead(pin) != HIGH) return false;
    delayMicroseconds(20);
  }
  return true;
}
bool doorsClosed() { return !isHigh(PIN_DOORS); }
void motorsOn()  { digitalWrite(PIN_EN, LOW); delay(5); }
void motorsOff() { digitalWrite(PIN_EN, HIGH); }

void show(const char *a, const char *b) {
  if (!lcd) return;
  char line[17];
  snprintf(line, sizeof line, "%-16s", a); lcd->setCursor(0, 0); lcd->print(line);
  snprintf(line, sizeof line, "%-16s", b); lcd->setCursor(0, 1); lcd->print(line);
}

// ---------- Points code ----------
// tools/check_points_code.py compiles this part alone and compares it with tools/points_code.py.
// HMAC-SHA256 through PSA: newer esp32 cores no longer have mbedtls_md_hmac.
bool hmac256(const uint8_t key[32], const uint8_t *msg, size_t len, uint8_t mac[32]) {
  psa_key_attributes_t a = PSA_KEY_ATTRIBUTES_INIT;
  psa_set_key_type(&a, PSA_KEY_TYPE_HMAC);
  psa_set_key_usage_flags(&a, PSA_KEY_USAGE_SIGN_MESSAGE);
  psa_set_key_algorithm(&a, PSA_ALG_HMAC(PSA_ALG_SHA_256));
  psa_key_id_t id;
  size_t got = 0;
  if (psa_crypto_init() != PSA_SUCCESS || psa_import_key(&a, key, 32, &id) != PSA_SUCCESS) return false;
  bool ok = psa_mac_compute(id, PSA_ALG_HMAC(PSA_ALG_SHA_256), msg, len, mac, 32, &got) == PSA_SUCCESS;
  psa_destroy_key(id);
  return ok && got == 32;
}
void pointsCode(const uint8_t key[32], uint16_t machine, uint32_t counter, uint8_t plastic,
                uint8_t metal, char out[12]) {
  uint8_t msg[9] = {1, (uint8_t)(machine >> 8), (uint8_t)machine, (uint8_t)(counter >> 24),
                    (uint8_t)(counter >> 16), (uint8_t)(counter >> 8), (uint8_t)counter, plastic, metal};
  uint8_t mac[32];
  out[0] = 0;
  if (!hmac256(key, msg, sizeof msg, mac)) return;
  uint64_t n = 0;
  for (int i = 0; i < 8; i++) n = n << 8 | mac[i];
  n %= 10000000000ULL;
  snprintf(out, 12, "%05lu %05lu", (unsigned long)(n / 100000), (unsigned long)(n % 100000));
}
void testKey(uint8_t key[32]) { for (int i = 0; i < 32; i++) key[i] = i; }   // public on purpose
// ---------- End of points code ----------

void loadKey() {
  machineId = store.getUShort("machine", 0);
  if (machineId == 0 || store.getBytesLength("pkey") != 32 || store.getBytes("pkey", machineKey, 32) != 32) {
    machineId = 0;
    testKey(machineKey);
    Serial.println("NO SECRET KEY: the codes are TEST codes. Run ecopulse_provision once.");
  }
}

// The new counter is saved and read back BEFORE any code exists, so a power cut can
// only skip a number, never use one twice. If saving fails there is no code.
void startSession() {
  uint32_t next = store.getUInt("session", 0) + 1;
  bool saved = next != 0 && store.putUInt("session", next) == 4 && store.getUInt("session", 0) == next;
  sessionCounter = saved ? next : 0;
  sessionPlastic = sessionMetal = 0;
  sessionOpen = true;
  sessionFull = false;
  if (saved) Serial.printf("Session %lu started\n", (unsigned long)next);
  else Serial.println("Session number NOT saved: no code for this session");
}

void endSession(const char *why) {
  sessionOpen = false;
  sessionEnd = millis();
  Serial.printf("Session %lu ended: %s\n", (unsigned long)sessionCounter, why);
}

void showCode() {
  char line[17];
  snprintf(line, sizeof line, "P%d M%d %s", sessionPlastic, sessionMetal, machineId ? "code:" : "TEST");
  show(line, codeText);
}

// Counts an accepted item and makes the code for everything in this session so far.
void addToSession(bool plastic) {
  if (!sessionOpen) startSession();
  if (plastic) sessionPlastic++; else sessionMetal++;
  lastItemAt = lastUserSeen = millis();
  codeText[0] = 0;
  if (sessionCounter) pointsCode(machineKey, machineId, sessionCounter, sessionPlastic, sessionMetal, codeText);
  if (codeText[0]) showCode(); else show("Item accepted", "No code, sorry");
  Serial.printf("CODE %s machine=%u counter=%lu plastic=%d metal=%d%s\n", codeText[0] ? codeText : "none",
                machineId, (unsigned long)sessionCounter, sessionPlastic, sessionMetal, machineId ? "" : " TEST");
}

// What the display says while the machine waits
void idleScreen() {
  if (codeText[0]) showCode();
  else if (state == ST_FAULT) show("Out of service", faultText.c_str());
  else if (state == ST_DOOR) show("Door open", "Motors stopped");
  else if (fullPlastic && fullMetal) show("Bins are full", "Sorry");
  else show("EcoPulse ready", "Come closer");
}

// Ends the session and later clears the code. Runs whenever the machine waits.
void sessionTick() {
  unsigned long now = millis();
  if (sessionOpen) {
    if (now - lastUserSeen >= USER_GONE_MS) endSession("nobody in front");
    else if (now - lastItemAt >= SESSION_IDLE_MS) endSession("no more items");
  } else if (codeText[0] && now - sessionEnd >= CODE_HOLD_MS) {
    codeText[0] = 0;
    idleScreen();
  }
}

void go(State next) {
  if (next == state) return;
  Serial.printf("[%lu] %s -> %s\n", millis(), STATE_NAME[state], STATE_NAME[next]);
  state = next;
}

void fault(const String &why) {
  motorsOff();                     // the shutter falls closed on its own
  digitalWrite(PIN_LED, LOW);
  faultText = why;
  Serial.println("FAULT: " + why + "  (fix it, then send r)");
  go(ST_FAULT);
  idleScreen();                    // a code already earned stays readable first
}

void doorStop() {
  motorsOff();
  digitalWrite(PIN_LED, LOW);
  Serial.println("Service door open: motors off");
  go(ST_DOOR);
  idleScreen();
}

// ---------- Ultrasonic: median of 3, -1 = no echo ----------
int pingCm(int trig, int echo) {
  int v[3];
  for (int i = 0; i < 3; i++) {
    digitalWrite(trig, HIGH); delayMicroseconds(10); digitalWrite(trig, LOW);
    unsigned long us = pulseIn(echo, HIGH, 30000);
    v[i] = us ? (int)(us / 58) : -1;
    delay(60);                     // let the shared TRIG echoes die out
  }
  if (v[0] > v[1]) std::swap(v[0], v[1]);
  if (v[1] > v[2]) std::swap(v[1], v[2]);
  if (v[0] > v[1]) std::swap(v[0], v[1]);
  return v[1];
}
bool userPresent() { int d = pingCm(PIN_TRIG_BINS, PIN_ECHO_USER); return d >= 0 && d < USER_CM; }
bool itemPresent() { int d = pingCm(PIN_TRIG_ITEM, PIN_ECHO_ITEM); return d >= 0 && d < ITEM_CM; }

void checkBins() {                 // a silent bin sensor counts as a full bin
  int p = pingCm(PIN_TRIG_BINS, PIN_ECHO_PLASTIC);
  int m = pingCm(PIN_TRIG_BINS, PIN_ECHO_METAL);
  bool fp = p < BIN_FULL_CM, fm = m < BIN_FULL_CM;
  if (fp != fullPlastic || fm != fullMetal)
    Serial.printf("Bins: plastic %d cm%s, metal %d cm%s\n", p, fp ? " FULL" : "", m, fm ? " FULL" : "");
  fullPlastic = fp; fullMetal = fm;
  lastBinCheck = millis();
}

// ---------- Motion ----------
// Steps until stopNow() is true. A door opening stops it at once.
Move moveUntil(int stepPin, int dirPin, int dir, long maxSteps, unsigned slowUs,
               unsigned fastUs, bool (*stopNow)(), long *done = nullptr) {
  digitalWrite(dirPin, dir);
  delayMicroseconds(5);
  long n = 0;
  Move result = MV_NOT_REACHED;
  for (;;) {
    if (!doorsClosed()) { motorsOff(); result = MV_DOOR; break; }
    if (stopNow && stopNow()) { result = MV_OK; break; }
    if (n >= maxSteps) break;
    long edge = min(n, maxSteps - n);
    unsigned us = edge >= RAMP_STEPS ? fastUs
                : slowUs - (unsigned long)(slowUs - fastUs) * edge / RAMP_STEPS;
    digitalWrite(stepPin, HIGH); delayMicroseconds(5); digitalWrite(stepPin, LOW);
    delayMicroseconds(us);
    n++;
    if (n % 200 == 0) yield();
  }
  if (done) *done = n;
  return result;
}
bool atClosed() { return isLow(PIN_SW_CLOSED); }
bool atOpen()   { return isLow(PIN_SW_OPEN); }
bool atHome()   { return isLow(PIN_SW_HOME); }
bool notHome()  { return isHigh(PIN_SW_HOME); }
bool atEnd()    { return isHigh(PIN_SW_ENDS); }
bool notEnd()   { return isLow(PIN_SW_ENDS); }
bool homeOrEnd() { return atHome() || atEnd(); }

Move tilt(int dir, long steps, bool (*stop)(), long *done = nullptr, bool slow = false) {
  return moveUntil(PIN_TILT_STEP, PIN_TILT_DIR, dir, steps, TILT_SLOW_US,
                   slow ? TILT_SLOW_US : TILT_FAST_US, stop, done);
}
Move shutter(int dir, bool (*stop)()) {
  return moveUntil(PIN_SHUT_STEP, PIN_SHUT_DIR, dir, SHUT_90 * 115 / 100,
                   SHUT_SLOW_US, SHUT_FAST_US, stop);
}

// Returns true when the cradle is centred. Otherwise it has set fault/door state.
bool homeCradle() {
  Serial.println("Homing the cradle");
  motorsOn();
  Move m;
  if (atEnd()) {                   // at an end, or a cut wire: find out slowly
    m = tilt(DIR_LEFT, TILT_10, notEnd, nullptr, true);
    if (m == MV_NOT_REACHED) m = tilt(DIR_RIGHT, TILT_10 * 2, notEnd, nullptr, true);
    if (m == MV_DOOR) { doorStop(); return false; }
    if (m != MV_OK) { fault("End switch wire"); return false; }
  }
  int dir = DIR_LEFT;
  if (!atHome()) {
    m = tilt(dir, TILT_75 * 2, homeOrEnd, nullptr, true);
    if (m == MV_OK && !atHome()) { // hit the left end: home is to the right
      dir = DIR_RIGHT;
      m = tilt(dir, TILT_10, notEnd, nullptr, true);
      if (m == MV_OK) m = tilt(dir, TILT_75 * 2, homeOrEnd, nullptr, true);
    }
    if (m == MV_DOOR) { doorStop(); return false; }
    if (m != MV_OK || !atHome()) { fault("Home not found"); return false; }
  } else {                         // already inside: go to one edge first
    m = tilt(DIR_RIGHT, TILT_10 * 2, notHome, nullptr, true);
    if (m == MV_OK) m = tilt(DIR_LEFT, TILT_10, atHome, nullptr, true);
    if (m == MV_DOOR) { doorStop(); return false; }
    if (m != MV_OK) { fault("Home sw stuck"); return false; }
  }
  long width = 0;                  // cross the switch window, return to its middle
  m = tilt(dir, TILT_10 * 2, notHome, &width, true);
  if (m == MV_OK) {
    m = tilt(!dir, width / 2, nullptr, nullptr, true);
    if (m == MV_NOT_REACHED) m = MV_OK;  // a fixed distance is meant to run out
  }
  if (m == MV_DOOR) { doorStop(); return false; }
  if (m != MV_OK || !atHome()) { fault("Home sw stuck"); return false; }
  Serial.printf("Cradle centred, home window %ld steps\n", width);
  return true;
}

bool openShutter() {
  motorsOn();
  if (!atHome() && !homeCradle()) return false;  // never open over a tilted cradle
  Move m = shutter(DIR_OPEN, atOpen);
  if (m == MV_DOOR) { doorStop(); return false; }
  if (m != MV_OK) { fault("Shutter stuck"); return false; }
  return true;
}
bool closeShutter() {
  for (int i = 1; i <= CLOSE_TRIES; i++) {
    Move m = shutter(DIR_CLOSE, atClosed);
    if (m == MV_OK) return true;
    if (m == MV_DOOR) { doorStop(); return false; }
    Serial.printf("Shutter blocked, try %d/%d: opening again\n", i, CLOSE_TRIES);
    show("Clear the port", "please");
    if (i < CLOSE_TRIES) {
      m = shutter(DIR_OPEN, atOpen);
      if (m == MV_DOOR) { doorStop(); return false; }
      delay(1500);
    }
  }
  fault("Shutter blocked");
  return false;
}

// ---------- Camera ----------
// Answered by the Raspberry Pi (ecopulse_pi.py) or, without a Pi, by ecopulse_camera.ino.
// 115200 baud is ASSUMED, the CAD does not give it: send "SNAP\n", get "PLASTIC,0.93" / "METAL,0.88" / "NONE,0.00"
Item askCamera(float &conf) {
  while (Serial2.available()) Serial2.read();
  Serial2.print("SNAP\n");
  String line;
  conf = 0;
  unsigned long t0 = millis();
  while (millis() - t0 < CAM_TIMEOUT_MS) {
    while (Serial2.available()) {
      char c = Serial2.read();
      if (c != '\n') { if (line.length() < 40) line += c; continue; }
      line.trim();
      int comma = line.indexOf(',');
      if (comma < 0) { line = ""; continue; }
      conf = line.substring(comma + 1).toFloat();
      Serial.println("Camera: " + line);
      if (line.startsWith("PLASTIC")) return IT_PLASTIC;
      if (line.startsWith("METAL")) return IT_METAL;
      return IT_UNKNOWN;
    }
    delay(5);
  }
  Serial.println("Camera: no answer");
  return IT_UNKNOWN;
}

// Three metal sensors in parallel: any one of them means metal. How many cans they
// still miss has not been tested, so "no metal" is not used as proof.
// "Metal" together with a plastic verdict is a conflict: give the item back.
Item identify() {
  float conf;
  Item cam = askCamera(conf);
  bool metal = isLow(PIN_METAL);
  Serial.printf("Metal sensor: %s\n", metal ? "METAL" : "nothing");
  if (cam == IT_UNKNOWN || conf < CAM_MIN_CONF) return IT_UNKNOWN;
  if (cam == IT_PLASTIC && metal) return IT_UNKNOWN;
  return cam;
}

// ---------- One full tip into a bin ----------
bool dump(Item item) {
  if (!atClosed()) { fault("Shutter not shut"); return false; }
  long done = 0;
  Move m = tilt(item == IT_PLASTIC ? DIR_LEFT : DIR_RIGHT, TILT_75 * 110 / 100, atEnd, &done);
  if (m == MV_DOOR) { doorStop(); return false; }
  if (m != MV_OK) { fault("Cradle stuck"); return false; }
  if (done < TILT_75 * 85 / 100) { fault("End switch wire"); return false; }
  Serial.printf("Tipped %s in %ld steps\n", item == IT_PLASTIC ? "LEFT" : "RIGHT", done);
  delay(DUMP_HOLD_MS);
  return true;
}

void printStatus() {
  Serial.printf("STATUS state=%s plastic=%ld metal=%ld returned=%ld | closed=%d open=%d home=%d ends=%d doors=%d metal=%d\n",
    STATE_NAME[state], countPlastic, countMetal, countReturned,
    digitalRead(PIN_SW_CLOSED), digitalRead(PIN_SW_OPEN), digitalRead(PIN_SW_HOME),
    digitalRead(PIN_SW_ENDS), digitalRead(PIN_DOORS), digitalRead(PIN_METAL));
  Serial.printf("POINTS machine=%u%s last session=%lu %s\n", machineId, machineId ? "" : " (TEST key)",
    (unsigned long)store.getUInt("session", 0), sessionOpen ? "open" : "ended");
}

// ---------- Main sequence ----------
Item current = IT_UNKNOWN;

// "k 1 42 3 2": always the public test key, so a USB cable cannot make real codes.
void testCommand(const String &line) {
  unsigned long machine, counter, plastic, metal;
  if (sscanf(line.c_str(), "k %lu %lu %lu %lu", &machine, &counter, &plastic, &metal) != 4 ||
      machine > 65535 || plastic > 255 || metal > 255) {
    Serial.println("Use: k <machine> <counter> <plastic> <metal>");
    return;
  }
  uint8_t key[32];
  char code[12];
  testKey(key);
  pointsCode(key, machine, counter, plastic, metal, code);
  Serial.printf("TEST CODE %s\n", code);
}
unsigned long stateStart = 0;

void setup() {
  pinMode(PIN_EN, OUTPUT);         // first of all: drivers off (R1 holds them off before this)
  digitalWrite(PIN_EN, HIGH);
  for (int p : {PIN_SHUT_STEP, PIN_SHUT_DIR, PIN_TILT_STEP, PIN_TILT_DIR,
                PIN_TRIG_BINS, PIN_TRIG_ITEM, PIN_LED}) {
    pinMode(p, OUTPUT); digitalWrite(p, LOW);
  }
  for (int p : {PIN_SW_CLOSED, PIN_SW_OPEN, PIN_SW_HOME, PIN_SW_ENDS, PIN_DOORS, PIN_METAL})
    pinMode(p, INPUT_PULLUP);
  for (int p : {PIN_ECHO_PLASTIC, PIN_ECHO_METAL, PIN_ECHO_ITEM, PIN_ECHO_USER})
    pinMode(p, INPUT);
  Serial.begin(115200);
  Serial2.begin(115200, SERIAL_8N1, PIN_CAM_RX, PIN_CAM_TX);
  Wire.begin(PIN_SDA, PIN_SCL);
  for (int address : {0x27, 0x3F}) {   // the two usual addresses of these displays
    Wire.beginTransmission(address);
    if (Wire.endTransmission() != 0) continue;
    lcd = new LiquidCrystal_I2C(address, 16, 2);
    lcd->init();
    lcd->backlight();
    break;
  }
  Serial.println("\nEcoPulse controller. Commands: s = status, r = reset, z = clear counters, k = test code");
  if (!lcd) Serial.println("No display found: running without it");
  store.begin("ecopulse", false);
  countPlastic = store.getLong("plastic", 0);
  countMetal = store.getLong("metal", 0);
  loadKey();
  show("EcoPulse", "Starting...");
}

void loop() {
  static String typed;             // the k command needs a whole line, or a 3 s pause
  static unsigned long typedAt = 0;
  if (typed.length() && millis() - typedAt > 3000) { testCommand(typed); typed = ""; }
  while (Serial.available()) {
    char c = Serial.read();
    if (typed.length() || c == 'k') {
      if (c == '\n' || c == '\r') { testCommand(typed); typed = ""; }
      else if (typed.length() < 40) typed += c;
      typedAt = millis();
      continue;
    }
    if (c == 's') printStatus();
    if (c == 'r' && state == ST_FAULT) go(ST_BOOT);
    if (c == 'z') {
      countPlastic = countMetal = countReturned = 0;
      store.putLong("plastic", 0);
      store.putLong("metal", 0);
      Serial.println("Counters cleared");   // the session number is never cleared
    }
  }
  if (state != ST_FAULT && state != ST_DOOR && !doorsClosed()) { doorStop(); return; }

  switch (state) {
    case ST_BOOT:
      motorsOff();
      delay(1000);                 // let the shutter fall closed
      if (!atClosed()) { fault("Shutter not shut"); break; }
      if (!homeCradle()) break;
      if (itemPresent()) {         // left over from a door stop or power cut
        Serial.println("Item already in the cradle: giving it back");
        go(ST_RETURN_ITEM);
        break;
      }
      motorsOff();
      checkBins();
      go(ST_IDLE);
      idleScreen();
      break;

    case ST_IDLE: {
      if (millis() - lastBinCheck > 2000) {
        bool before = fullPlastic && fullMetal;
        checkBins();
        if (before != (fullPlastic && fullMetal)) idleScreen();
      }
      bool user = userPresent();
      if (user) lastUserSeen = millis();
      sessionTick();
      if (fullPlastic && fullMetal) break;
      if (waitUserLeaves && !user) waitUserLeaves = false;
      if (user && !waitUserLeaves && !(sessionFull && codeText[0])) {
        if (!sessionOpen) codeText[0] = 0;   // a new person: the old code is not theirs
        go(ST_OPEN);
      }
      break;
    }

    case ST_OPEN:
      show(sessionOpen ? "Opening..." : "Welcome", codeText[0] ? codeText : "Opening...");
      if (!openShutter()) break;
      show("Put ONE item in", codeText[0] ? codeText : "then move hand");
      stateStart = millis();
      go(ST_WAIT_ITEM);
      break;

    case ST_WAIT_ITEM: {
      static unsigned long seenSince = 0;
      if (itemPresent()) {
        if (!seenSince) seenSince = millis();
        if (millis() - seenSince >= ITEM_STABLE_MS) { seenSince = 0; go(ST_CLOSE); }
        break;
      }
      seenSince = 0;
      if (userPresent()) lastUserSeen = millis();
      bool wasOpen = sessionOpen;
      sessionTick();               // the next person must not join this session
      bool left = wasOpen && !sessionOpen && millis() - lastUserSeen >= USER_GONE_MS;
      if (left || millis() - stateStart > ITEM_WAIT_MS) {
        Serial.println(left ? "User left: closing" : "No item: closing");
        if (!closeShutter()) break;
        motorsOff();
        waitUserLeaves = !left;    // do not flap while the same person stands there
        idleScreen();
        go(ST_IDLE);
      }
      break;
    }

    case ST_CLOSE:
      show("Closing", "Keep hands off");
      if (closeShutter()) go(ST_IDENTIFY);
      break;

    case ST_IDENTIFY:
      show("Checking item", "...");
      digitalWrite(PIN_LED, HIGH);
      delay(300);
      current = identify();
      digitalWrite(PIN_LED, LOW);
      checkBins();
      if (current == IT_UNKNOWN) {
        Serial.println("Decision: UNKNOWN, giving it back");
        go(ST_RETURN_ITEM);
      } else if (current == IT_PLASTIC ? fullPlastic : fullMetal) {
        Serial.println("Decision: that bin is full, giving it back");
        go(ST_RETURN_ITEM);
      } else {
        Serial.printf("Decision: %s\n", current == IT_PLASTIC ? "PLASTIC" : "METAL");
        go(ST_DUMP);
      }
      break;

    case ST_DUMP:
      show(current == IT_PLASTIC ? "Plastic" : "Metal", "Sorting...");
      if (dump(current)) go(ST_CENTRE);
      break;

    case ST_CENTRE: {
      Move m = tilt(current == IT_PLASTIC ? DIR_RIGHT : DIR_LEFT, TILT_75 * 110 / 100, atHome);
      if (m == MV_DOOR) { doorStop(); break; }
      if (!homeCradle()) break;    // re-centres every cycle, so errors never add up
      motorsOff();
      show("Thank you", "Checking...");
      unsigned long t0 = millis();
      bool gone = false;
      while (!(gone = !itemPresent()) && millis() - t0 < ITEM_GONE_MS) {
        if (!doorsClosed()) break;
      }
      if (!doorsClosed()) { doorStop(); break; }
      if (!gone) { fault("Item stuck"); break; }
      if (current == IT_PLASTIC) store.putLong("plastic", ++countPlastic);
      else store.putLong("metal", ++countMetal);
      Serial.printf("EVENT {\"item\":\"%s\"}\n", current == IT_PLASTIC ? "plastic" : "metal");
      addToSession(current == IT_PLASTIC);   // the points are worked out by the server
      delay(2000);
      checkBins();
      lastUserSeen = millis();
      waitUserLeaves = false;      // the same person may add another item
      if (sessionPlastic + sessionMetal >= SESSION_MAX_ITEMS) {
        endSession("full");        // the next item needs a new code: leave time to copy this one
        sessionFull = waitUserLeaves = true;
      }
      go(ST_IDLE);
      break;
    }

    case ST_RETURN_ITEM: {
      show("Not accepted", "Take it back");
      if (!openShutter()) break;
      unsigned long t0 = millis();
      bool gone = false;
      while (!(gone = !itemPresent()) && millis() - t0 < TAKE_BACK_MS) {
        if (!doorsClosed()) break;
      }
      if (!doorsClosed()) { doorStop(); break; }
      if (!gone) { fault("Item left inside"); break; }
      delay(1000);                 // time to pull the hand out
      if (!closeShutter()) break;
      motorsOff();
      countReturned++;
      waitUserLeaves = true;
      lastItemAt = lastUserSeen = millis();
      idleScreen();
      go(ST_IDLE);
      break;
    }

    case ST_DOOR:
      sessionTick();
      if (doorsClosed()) {
        delay(500);                // must stay closed, not bounce
        if (doorsClosed()) { Serial.println("Doors closed: starting again"); go(ST_BOOT); }
      }
      break;

    case ST_FAULT:
      sessionTick();
      delay(50);
      break;
  }
}
