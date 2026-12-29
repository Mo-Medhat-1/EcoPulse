/*
  EcoPulse - part-by-part check of the wiring (main ESP32-WROOM-32). Arduino C++.
  Board in Arduino IDE: "ESP32 Dev Module". No library needed.
  Upload this BEFORE ecopulse_main. Nothing moves until you ask for it.
  Never run on real hardware.

  Open the Serial Monitor at 115200 and send one character:
    h  help                     w  watch all switches, doors and the metal sensor
    u  four distance sensors    l  chamber lights on / off
    c  camera answer            d  display (I2C search)
    1 / 2  shutter motor, a short move each way
    3 / 4  cradle motors, a short move each way
    x  motors off
  Motor moves are slow and short. They stop when a door opens, a switch is reached
  or you send any character. Keep hands out, with the E-stop in reach.
*/
#include <Wire.h>

const int PIN_SHUT_STEP = 25, PIN_SHUT_DIR = 26, PIN_TILT_STEP = 27, PIN_TILT_DIR = 14, PIN_EN = 13;
const int PIN_SW_CLOSED = 32, PIN_SW_OPEN = 33, PIN_SW_HOME = 4, PIN_SW_ENDS = 16;
const int PIN_DOORS = 17;          // 4 doors in series: left, right, battery, back
const int PIN_TRIG_BINS = 18, PIN_TRIG_ITEM = 19;
const int PIN_ECHO_PLASTIC = 34, PIN_ECHO_METAL = 35, PIN_ECHO_ITEM = 36, PIN_ECHO_USER = 39;
const int PIN_METAL = 23, PIN_CAM_TX = 5, PIN_CAM_RX = 15, PIN_LED = 2, PIN_SDA = 21, PIN_SCL = 22;

const long SHUT_JOG = 100;         // 22.5 degrees at 1/8 step, direct drive
const long TILT_JOG = 133;         // 10 degrees at 1/8 step through the 20T:60T belt
const unsigned JOG_US = 4000;      // time between steps: slow on purpose

void help() {
  Serial.println("\nh help | w switches | u distance | l lights | c camera | d display");
  Serial.println("1/2 shutter move | 3/4 cradle move | x motors off");
}

void motorsOff() { digitalWrite(PIN_EN, HIGH); }
bool doorOpen() { return digitalRead(PIN_DOORS) == HIGH; }

void printSwitches() {
  Serial.printf("shutter closed:%s  shutter open:%s  cradle centre:%s  cradle end:%s  doors:%s  metal:%s\n",
    digitalRead(PIN_SW_CLOSED) ? "-" : "ON", digitalRead(PIN_SW_OPEN) ? "-" : "ON",
    digitalRead(PIN_SW_HOME) ? "-" : "ON", digitalRead(PIN_SW_ENDS) ? "AT END or wire cut" : "-",
    doorOpen() ? "OPEN or wire cut" : "closed", digitalRead(PIN_METAL) ? "-" : "METAL");
}

void watchSwitches() {
  Serial.println("Press each switch by hand. Open the 4 doors one at a time: left, right, battery, back.\n"
                 "Hold metal at each of the 3 metal sensors in turn. Send any character to stop.");
  int last = -1;
  while (!Serial.available()) {
    int now = 0;
    for (int p : {PIN_SW_CLOSED, PIN_SW_OPEN, PIN_SW_HOME, PIN_SW_ENDS, PIN_DOORS, PIN_METAL}) now = now * 2 + digitalRead(p);
    if (now != last) { printSwitches(); last = now; }
    delay(30);
  }
}

void distance(const char *name, int trig, int echo) {
  digitalWrite(trig, HIGH); delayMicroseconds(10); digitalWrite(trig, LOW);
  unsigned long us = pulseIn(echo, HIGH, 30000);
  if (us) Serial.printf("%s %lu cm   ", name, us / 58);
  else Serial.printf("%s NO ECHO   ", name);
  delay(60);
}

void testDistance() {
  Serial.println("Hold a hand in front of each sensor. Send any character to stop.\n"
                 "The user sensor (JSN-SR04T) cannot see closer than about 20-25 cm: test it at 40 cm or more.");
  while (!Serial.available()) {
    distance("plastic", PIN_TRIG_BINS, PIN_ECHO_PLASTIC);
    distance("metal", PIN_TRIG_BINS, PIN_ECHO_METAL);
    distance("item", PIN_TRIG_ITEM, PIN_ECHO_ITEM);
    distance("user", PIN_TRIG_BINS, PIN_ECHO_USER);
    Serial.println();
    delay(400);
  }
}

void testCamera() {
  while (Serial2.available()) Serial2.read();
  Serial2.print("\nPING\n");
  String line;
  unsigned long t0 = millis();
  while (millis() - t0 < 2000) {
    if (!Serial2.available()) { delay(2); continue; }
    char c = Serial2.read();
    if (c == '\n') break;
    if (line.length() < 40) line += c;
  }
  line.trim();
  if (line == "READY") Serial.println("Camera: OK, it answers and works");
  else if (line == "NOCAM") Serial.println("Something answers, but the camera does not work: check the ribbon, and with a Raspberry Pi its USB cable");
  else Serial.println("Camera: NO ANSWER. Check that the Raspberry Pi program runs (or the camera board has power), GND, and that TX and RX cross over");
}

void testDisplay() {
  int found = 0;
  for (int a = 1; a < 127; a++) {
    Wire.beginTransmission(a);
    if (Wire.endTransmission() == 0) { Serial.printf("I2C device at 0x%02X\n", a); found++; }
  }
  if (!found) Serial.println("No I2C device. Normal if no display is fitted.");
}

// Moves a few steps. A switch that is already pressed does not stop it, so it can leave the switch.
void jog(const char *name, int stepPin, int dirPin, int dir, long steps, int swA, int swB, int swEnd) {
  if (doorOpen()) { Serial.println("A door is open: no movement"); return; }
  int a0 = swA < 0 ? 0 : digitalRead(swA), b0 = swB < 0 ? 0 : digitalRead(swB), e0 = swEnd < 0 ? 1 : digitalRead(swEnd);
  if (swEnd >= 0 && e0 == HIGH) Serial.println("Note: already at an end, or the end wire is cut");
  Serial.printf("%s, direction pin %s, %ld steps\n", name, dir ? "HIGH" : "LOW", steps);
  digitalWrite(dirPin, dir);
  digitalWrite(PIN_EN, LOW);
  delay(5);
  const char *why = "done";
  long n = 0;
  for (; n < steps; n++) {
    if (doorOpen()) { why = "STOPPED: door opened"; break; }
    if (Serial.available()) { why = "STOPPED by you"; break; }
    if ((swA >= 0 && a0 == HIGH && digitalRead(swA) == LOW) || (swB >= 0 && b0 == HIGH && digitalRead(swB) == LOW)) { why = "reached a switch"; break; }
    if (swEnd >= 0 && e0 == LOW && digitalRead(swEnd) == HIGH) { why = "STOPPED: end switch"; break; }
    digitalWrite(stepPin, HIGH); delayMicroseconds(5); digitalWrite(stepPin, LOW);
    delayMicroseconds(JOG_US);
  }
  motorsOff();
  Serial.printf("%s after %ld steps. Motors off.\n", why, n);
  printSwitches();
}

void setup() {
  pinMode(PIN_EN, OUTPUT);
  motorsOff();
  for (int p : {PIN_SHUT_STEP, PIN_SHUT_DIR, PIN_TILT_STEP, PIN_TILT_DIR, PIN_TRIG_BINS, PIN_TRIG_ITEM, PIN_LED}) {
    pinMode(p, OUTPUT); digitalWrite(p, LOW);
  }
  for (int p : {PIN_SW_CLOSED, PIN_SW_OPEN, PIN_SW_HOME, PIN_SW_ENDS, PIN_DOORS, PIN_METAL}) pinMode(p, INPUT_PULLUP);
  for (int p : {PIN_ECHO_PLASTIC, PIN_ECHO_METAL, PIN_ECHO_ITEM, PIN_ECHO_USER}) pinMode(p, INPUT);
  Serial.begin(115200);
  Serial2.begin(115200, SERIAL_8N1, PIN_CAM_RX, PIN_CAM_TX);
  Wire.begin(PIN_SDA, PIN_SCL);
  delay(300);
  Serial.println("\nEcoPulse part test. Motors are off.");
  help();
}

void loop() {
  static bool light = false;
  if (!Serial.available()) { delay(10); return; }
  char command = Serial.read();
  delay(20);                       // drop the line ending, or it would stop a move at once
  while (Serial.available()) Serial.read();
  switch (command) {
    case 'h': help(); break;
    case 'w': watchSwitches(); break;
    case 'u': testDistance(); break;
    case 'l': light = !light; digitalWrite(PIN_LED, light); Serial.println(light ? "Lights ON" : "Lights OFF"); break;
    case 'c': testCamera(); break;
    case 'd': testDisplay(); break;
    // No end switch for the shutter: 22.5 degrees at a time, watching the two position switches.
    case '1': jog("Shutter", PIN_SHUT_STEP, PIN_SHUT_DIR, HIGH, SHUT_JOG, PIN_SW_CLOSED, PIN_SW_OPEN, -1); break;
    case '2': jog("Shutter", PIN_SHUT_STEP, PIN_SHUT_DIR, LOW, SHUT_JOG, PIN_SW_CLOSED, PIN_SW_OPEN, -1); break;
    case '3': jog("Cradle", PIN_TILT_STEP, PIN_TILT_DIR, LOW, TILT_JOG, -1, PIN_SW_HOME, PIN_SW_ENDS); break;
    case '4': jog("Cradle", PIN_TILT_STEP, PIN_TILT_DIR, HIGH, TILT_JOG, -1, PIN_SW_HOME, PIN_SW_ENDS); break;
    case 'x': motorsOff(); Serial.println("Motors off"); break;
  }
}
