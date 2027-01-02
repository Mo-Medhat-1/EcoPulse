/*
  EcoPulse - writes the machine's secret key once (ESP32-WROOM-32). Arduino C++.
  Never run on real hardware.

  Order: upload this, send the commands below, then upload ecopulse_main.
  Keep Tools > "Erase All Flash Before Sketch Upload" on "Disabled": erasing removes the
  key and the session number.
  The key is typed here and stays in this board. Never write it in a file of this project.

  Serial commands (115200, line ending "New Line"):
    machine 1          = number of this machine, 1 to 65535
    key <64 hex>       = the secret key, made by: python3 tools/points_code.py newkey
    counter 500        = raise the session number (only for a replaced or erased board)
    show               = what is stored. The key itself is never printed, only its check value
*/
#include <Preferences.h>
#include <psa/crypto.h>

Preferences store;                 // same place as ecopulse_main

// Same function as in ecopulse_main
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

int hexDigit(char c) {
  if (c >= '0' && c <= '9') return c - '0';
  if (c >= 'a' && c <= 'f') return c - 'a' + 10;
  if (c >= 'A' && c <= 'F') return c - 'A' + 10;
  return -1;
}

void setKey(const String &hex) {
  uint8_t key[32], back[32];
  bool ok = hex.length() == 64, test = true;
  for (int i = 0; ok && i < 32; i++) {
    int a = hexDigit(hex[2 * i]), b = hexDigit(hex[2 * i + 1]);
    ok = a >= 0 && b >= 0;
    key[i] = a << 4 | b;
    if (key[i] != i) test = false;
  }
  if (!ok) { Serial.println("The key must be exactly 64 hex characters. Nothing saved."); return; }
  if (test) { Serial.println("That is the public TEST key. Nothing saved."); return; }
  ok = store.putBytes("pkey", key, 32) == 32 && store.getBytes("pkey", back, 32) == 32 && !memcmp(key, back, 32);
  Serial.println(ok ? "Key saved" : "ERROR: the key was not saved");
}

void setMachine(long n) {
  if (n < 1 || n > 65535) { Serial.println("The machine number must be 1 to 65535"); return; }
  Serial.println(store.putUShort("machine", n) == 2 ? "Machine number saved" : "ERROR: not saved");
}

void setCounter(const String &text) {
  uint32_t n = strtoul(text.c_str(), nullptr, 10), now = store.getUInt("session", 0);
  if (n <= now) { Serial.printf("The session number only goes up. It is %lu now\n", (unsigned long)now); return; }
  Serial.println(store.putUInt("session", n) == 4 ? "Session number saved" : "ERROR: not saved");
}

void showStored() {
  uint8_t key[32], mac[32];
  Serial.printf("machine=%u session=%lu ", store.getUShort("machine", 0), (unsigned long)store.getUInt("session", 0));
  if (store.getBytesLength("pkey") != 32 || store.getBytes("pkey", key, 32) != 32) { Serial.println("key=NONE"); return; }
  const char *text = "EcoPulse key check";
  if (!hmac256(key, (const uint8_t *)text, strlen(text), mac)) { Serial.println("ERROR: no check value"); return; }
  Serial.printf("key check=%02x%02x%02x%02x (must match points_code.py)\n", mac[0], mac[1], mac[2], mac[3]);
}

void setup() {
  Serial.begin(115200);
  store.begin("ecopulse", false);
  Serial.println("\nEcoPulse key setup. Commands: machine <n>, key <64 hex>, counter <n>, show");
  showStored();
}

void loop() {
  static String line;
  while (Serial.available()) {
    char c = Serial.read();
    if (c != '\n') { if (line.length() < 100) line += c; continue; }
    line.trim();
    if (line.startsWith("key ")) setKey(line.substring(4));
    else if (line.startsWith("machine ")) setMachine(line.substring(8).toInt());
    else if (line.startsWith("counter ")) setCounter(line.substring(8));
    else if (line == "show") showStored();
    else if (line.length()) Serial.println("Unknown command");   // never echoes: it could be a key
    line = "";
  }
  delay(10);
}
