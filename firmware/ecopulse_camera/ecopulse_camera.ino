/*
  EcoPulse - camera board (ESP32-S3-CAM with OV3660). Arduino C++.
  Board in Arduino IDE: "ESP32S3 Dev Module", core "esp32 by Espressif Systems" 3.3.5.
  arduino-cli takes the settings below from sketch.yaml by itself; in the IDE set them by hand.
  Tools > PSRAM: "OPI PSRAM" for N8R8 / N16R8 modules (read the metal can on the board).
  Tools > Partition Scheme: "Huge APP (3MB No OTA/1MB SPIFFS)". The recognition model does not
  fit the default 1.2 MB.
  Tools > USB CDC On Boot: "Enabled", USB Mode: "Hardware CDC and JTAG".
  Never run on real hardware.

  The same upload works in both setups:

  1. With a Raspberry Pi 5 (the CAD of 29 Dec 2026; the Pi is NOT confirmed yet).
     This board only takes pictures. One USB cable to the Pi carries data and power, so
     connect no other 5 V. ASSUMED, the CAD only says "USB": use the board's native USB
     socket (GPIO 19/20, often marked "USB" or "OTG"), not the one behind a serial chip.
       receives "PHOTO" -> answers "JPG <bytes> <crc32>", then that many bytes, or "NOPHOTO"
       receives "PING"  -> answers "READY" or "NOCAM"
  2. Without a Pi: 5 V from the terminal strip, USB unplugged, and pins 47 / 21 wired to
     the main ESP32 through R20 and R21, 115200 baud:
       receives "SNAP"  -> answers "PLASTIC,0.93" / "METAL,0.88" / "NONE,0.00"
       receives "PING"  -> answers "READY" or "NOCAM"

  THE MODEL IS A FIRST VERSION, trained on public photos and never tried in the kiosk
  (ml/v1/README.md). It knows plastic, metal, other and empty. Other, empty and anything it is
  not sure of are answered NONE, so the main board gives the item back. Setup 1 does not use it.
  To train a better one, collect photos from inside the
  machine: join the Wi-Fi network this board prints on USB, open http://192.168.4.1
  and save photos of plastic, metal and other items.

  USB Serial commands for a person (115200):
    p / m / n = TEST ONLY, without a Pi: pretend every item is plastic / metal / nothing
    a         = back to the real answer
    i         = information, including the Wi-Fi password
*/
#ifndef BOARD_HAS_PSRAM
#pragma message("Tools > PSRAM is off: the recognition model will not run and every answer will be NONE.")
#endif
#include <Preferences.h>
#include <WebServer.h>
#include <WiFi.h>
#include "esp_camera.h"
#include "esp_random.h"
#include "esp_rom_crc.h"
#include "esp_heap_caps.h"
#include "jpeg_decoder.h"
#if ESP_ARDUINO_VERSION != ESP_ARDUINO_VERSION_VAL(3, 3, 5)
#pragma message("Tested with esp32 core 3.3.5 only. Other versions bring another TensorFlow Lite Micro.")
#endif
#include "eco_vision.h"            // the model itself is ecopulse_model.h, made by ml/export.py

// ---------- Link to the main board without a Pi (docs/spec.md, pins NOT confirmed) ----------
const int PIN_LINK_RX = 47, PIN_LINK_TX = 21;

// ---------- Camera pins ----------
// ASSUMED: the common ESP32-S3 camera layout (Freenove ESP32-S3-WROOM CAM, ESP32-S3-EYE).
// If the camera does not start, compare these with the pin map of your own board.
const int CAM_XCLK = 15, CAM_SDA = 4, CAM_SCL = 5, CAM_VSYNC = 6, CAM_HREF = 7, CAM_PCLK = 13;
const int CAM_D0 = 11, CAM_D1 = 9, CAM_D2 = 8, CAM_D3 = 10, CAM_D4 = 12, CAM_D5 = 18, CAM_D6 = 17, CAM_D7 = 16;
const int CAM_PWDN = -1, CAM_RESET = -1;

const char *WIFI_NAME = "EcoPulse-Camera";
const int STALE_FRAMES = 2;        // thrown away, so exposure settles after the light turns on

const size_t ARENA_BYTES = 400 * 1024;     // working memory of the model: about 325,000 bytes on an ESP32-S3 (ml/cpp/build.sh)
const unsigned long ANSWER_MS = 1800;      // the main board stops waiting at 2000 ms

enum Answer { AN_REAL, AN_PLASTIC, AN_METAL, AN_NONE };
Answer forced = AN_REAL;           // test answer, lost at every restart
HardwareSerial Link(1);
WebServer web(80);
Preferences store;
String wifiPassword;
bool cameraOk = false;
EcoVision vision;
const char *visionProblem = "not started yet";   // why there is no recognition, printed at every SNAP
struct { unsigned long stale, capture, decode, shrink, model; } took;   // microseconds of the last SNAP
SET_LOOP_TASK_STACK_SIZE(16 * 1024);   // the default 8 KB is tight for a web page and the model

// ---------- Camera ----------
bool startCamera() {
  camera_config_t c = {};
  c.ledc_channel = LEDC_CHANNEL_0;
  c.ledc_timer = LEDC_TIMER_0;
  c.pin_d0 = CAM_D0; c.pin_d1 = CAM_D1; c.pin_d2 = CAM_D2; c.pin_d3 = CAM_D3;
  c.pin_d4 = CAM_D4; c.pin_d5 = CAM_D5; c.pin_d6 = CAM_D6; c.pin_d7 = CAM_D7;
  c.pin_xclk = CAM_XCLK; c.pin_pclk = CAM_PCLK; c.pin_vsync = CAM_VSYNC; c.pin_href = CAM_HREF;
  c.pin_sccb_sda = CAM_SDA; c.pin_sccb_scl = CAM_SCL;
  c.pin_pwdn = CAM_PWDN; c.pin_reset = CAM_RESET;
  c.xclk_freq_hz = 20000000;
  c.pixel_format = PIXFORMAT_JPEG;
  c.jpeg_quality = 10;             // lower number = better picture
  c.grab_mode = CAMERA_GRAB_LATEST;
  if (psramFound()) {
    c.frame_size = FRAMESIZE_VGA;
    c.fb_location = CAMERA_FB_IN_PSRAM;
    c.fb_count = 2;
  } else {
    Serial.println("No PSRAM found: small pictures. Check Tools > PSRAM.");
    c.frame_size = FRAMESIZE_QVGA;
    c.fb_location = CAMERA_FB_IN_DRAM;
    c.fb_count = 1;
  }
  esp_err_t e = esp_camera_init(&c);
  if (e != ESP_OK) {
    Serial.printf("Camera did not start: 0x%x. Check the ribbon and the pin map.\n", e);
    return false;
  }
  sensor_t *s = esp_camera_sensor_get();
  Serial.printf("Camera started, sensor 0x%x%s\n", s->id.PID, s->id.PID == OV3660_PID ? " (OV3660)" : "");
  return true;
}

// The caller must give the frame back with esp_camera_fb_return().
camera_fb_t *takePhoto() {
  if (!cameraOk) return nullptr;
  unsigned long t0 = micros();
  for (int i = 0; i < STALE_FRAMES; i++) {
    camera_fb_t *old = esp_camera_fb_get();
    if (old) esp_camera_fb_return(old);
  }
  unsigned long t1 = micros();
  camera_fb_t *photo = esp_camera_fb_get();
  took.stale = t1 - t0;
  took.capture = micros() - t1;
  return photo;
}

// ---------- Recognition ----------
// The model works only with PSRAM: its memory does not fit beside the Wi-Fi. Without it the board
// keeps running and every answer is NONE.
void startVision() {
  uint8_t *arena = nullptr;
  if (!psramFound()) {
    visionProblem = "no PSRAM found. Check Tools > PSRAM and the module (N8R8 or N16R8)";
  } else if (!(arena = (uint8_t *)heap_caps_aligned_alloc(16, ARENA_BYTES, MALLOC_CAP_SPIRAM))) {
    visionProblem = "not enough free PSRAM for the model";
  } else if (!vision.begin(arena, ARENA_BYTES)) {
    visionProblem = "the model did not start, ARENA_BYTES may be too small";
    // arena is not freed: the interpreter may still point to it
  } else {
    visionProblem = nullptr;
    Serial.printf("Model ready: %u of %u bytes of PSRAM used\n", (unsigned)vision.arenaUsed(), (unsigned)ARENA_BYTES);
    return;
  }
  Serial.printf("NO RECOGNITION: %s. Every answer will be NONE. Free PSRAM: %u bytes\n", visionProblem,
                (unsigned)heap_caps_get_free_size(MALLOC_CAP_SPIRAM));
}

// JPEG -> small R,G,B picture (160 x 120 from VGA) -> model. Only a sure plastic or metal is answered.
Answer classify(const camera_fb_t *photo, float &confidence) {
  confidence = 0;
  if (visionProblem) { Serial.printf("NO RECOGNITION: %s\n", visionProblem); return AN_NONE; }
  esp_jpeg_image_cfg_t job = {};
  job.indata = photo->buf;
  job.indata_size = photo->len;
  job.out_format = JPEG_IMAGE_FORMAT_RGB888;
  job.out_scale = photo->width >= 4 * ECO_MODEL_SIDE ? JPEG_IMAGE_SCALE_1_4
                : photo->width >= 2 * ECO_MODEL_SIDE ? JPEG_IMAGE_SCALE_1_2 : JPEG_IMAGE_SCALE_0;
  esp_jpeg_image_output_t size = {};
  if (esp_jpeg_get_image_info(&job, &size) != ESP_OK) { Serial.println("Photo not readable"); return AN_NONE; }
  uint8_t *rgb = (uint8_t *)ps_malloc(size.output_len);
  if (!rgb) rgb = (uint8_t *)malloc(size.output_len);
  if (!rgb) { Serial.println("No memory for the photo"); return AN_NONE; }
  job.outbuf = rgb;
  job.outbuf_size = size.output_len;
  unsigned long t0 = micros();
  bool ok = esp_jpeg_decode(&job, &size) == ESP_OK;
  unsigned long t1 = micros();
  if (ok) vision.load(rgb, size.width, size.height);
  unsigned long t2 = micros();
  free(rgb);
  EcoResult r;
  ok = ok && vision.run(r);
  took.decode = t1 - t0;
  took.shrink = t2 - t1;
  took.model = micros() - t2;
  if (!ok) { Serial.println("Recognition failed"); return AN_NONE; }
  const char *CLASS_NAME[] = {"plastic", "metal", "other", "empty"};
  Serial.printf("Model: %s %.2f%s\n", CLASS_NAME[r.best], r.confidence, r.accepted ? "" : " -> not accepted");
  if (!r.accepted) return AN_NONE;
  confidence = r.confidence;
  return r.best == ECO_PLASTIC ? AN_PLASTIC : AN_METAL;
}

void answerSnap() {
  Answer a = AN_NONE;
  float confidence = 0;
  unsigned long t0 = millis();
  took = {};
  if (forced != AN_REAL) {
    a = forced;
    confidence = a == AN_NONE ? 0 : 0.99;
    Serial.println("TEST ANSWER, not recognition");
  } else {
    camera_fb_t *photo = takePhoto();
    if (photo) {
      a = classify(photo, confidence);
      esp_camera_fb_return(photo);
      Serial.printf("Times in us: old frames %lu, capture %lu, JPEG decode %lu, shrink %lu, model %lu | total %lu ms\n",
                    took.stale, took.capture, took.decode, took.shrink, took.model, millis() - t0);
      if (millis() - t0 > ANSWER_MS) {   // an old answer must never sort an item
        Serial.println("Too slow: answering NONE");
        a = AN_NONE;
        confidence = 0;
      }
    } else {
      Serial.println("No photo");
    }
  }
  const char *name = a == AN_PLASTIC ? "PLASTIC" : a == AN_METAL ? "METAL" : "NONE";
  Link.printf("%s,%.2f\n", name, confidence);
  Serial.printf("SNAP -> %s,%.2f\n", name, confidence);
}

// ---------- Raspberry Pi over USB ----------
// The checksum lets the Pi refuse a damaged picture. It is the usual CRC-32 (zlib).
void sendPhoto() {
  camera_fb_t *photo = takePhoto();
  if (!photo) { Serial.print("NOPHOTO\n"); return; }
  Serial.printf("JPG %u %08lx\n", (unsigned)photo->len, (unsigned long)esp_rom_crc32_le(0, photo->buf, photo->len));
  Serial.write(photo->buf, photo->len);
  esp_camera_fb_return(photo);
}

// ---------- Photo page ----------
const char PAGE[] PROGMEM = R"HTML(<!DOCTYPE html><html lang="ar" dir="rtl"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>كاميرا EcoPulse</title>
<style>body{font:18px system-ui;margin:0;padding:16px;max-width:640px;margin:auto;background:#f4f7f4;color:#152}
img{width:100%;border-radius:10px;background:#ccd;min-height:200px}button{font:inherit;padding:14px;margin:6px 0;width:100%;border:0;border-radius:10px;background:#176b3a;color:#fff}
.r{display:grid;grid-template-columns:1fr 1fr 1fr;gap:8px}.r button{background:#1d4f91}</style></head><body>
<h1>كاميرا EcoPulse</h1><img id="i" alt="آخر صورة"><button onclick="snap()">صوّر</button>
<p>الصورة دي لإيه؟ دوس عشان تتحفظ على جهازك:</p>
<div class="r"><button onclick="save('plastic')">بلاستيك</button><button onclick="save('metal')">معدن</button><button onclick="save('other')">حاجة تانية</button></div>
<p id="m" role="status"></p><script>
let b=null;const m=document.getElementById('m'),n={plastic:0,metal:0,other:0};
async function snap(){m.textContent='بيصوّر...';try{const r=await fetch('/photo.jpg?'+Date.now());if(!r.ok)throw 0;b=await r.blob();
const i=document.getElementById('i');URL.revokeObjectURL(i.src);i.src=URL.createObjectURL(b);m.textContent=''}catch(e){b=null;m.textContent='الكاميرا مردتش. راجع الشريطة.'}}
function save(k){if(!b){m.textContent='صوّر الأول.';return}const a=document.createElement('a');a.href=URL.createObjectURL(b);a.download=k+'_'+Date.now()+'.jpg';a.click();n[k]++;
m.textContent='اتحفظ: بلاستيك '+n.plastic+'، معدن '+n.metal+'، تانية '+n.other;b=null}snap()</script></body></html>)HTML";

void startWeb() {
  store.begin("camera", false);
  wifiPassword = store.getString("wifi", "");
  WiFi.mode(WIFI_AP);              // radio on first: the random numbers need it
  if (wifiPassword.length() < 10) { // made once on this board, never in the source code
    const char *letters = "abcdefghjkmnpqrstuvwxyz23456789";
    wifiPassword = "";
    for (int i = 0; i < 10; i++) wifiPassword += letters[esp_random() % strlen(letters)];
    store.putString("wifi", wifiPassword);
  }
  if (!WiFi.softAP(WIFI_NAME, wifiPassword.c_str())) Serial.println("Wi-Fi did not start");
  web.on("/", [] { web.send_P(200, "text/html; charset=utf-8", PAGE); });
  web.on("/photo.jpg", [] {
    camera_fb_t *photo = takePhoto();
    if (!photo) { web.send(503, "text/plain", "no photo"); return; }
    web.sendHeader("Cache-Control", "no-store");
    web.send_P(200, "image/jpeg", (const char *)photo->buf, photo->len);
    esp_camera_fb_return(photo);
  });
  web.begin();
}

void printInfo() {
  Serial.printf("Camera: %s | PSRAM: %s | answers: %s\n", cameraOk ? "ok" : "NOT WORKING",
                psramFound() ? "ok" : "none", forced != AN_REAL ? "TEST" : !visionProblem ? "real (model v1, public photos only)" : "always NONE, no recognition");
  if (visionProblem) Serial.printf("NO RECOGNITION: %s\n", visionProblem);
#if !ARDUINO_USB_CDC_ON_BOOT
  Serial.println("USB for the Raspberry Pi: OFF. Set Tools > USB CDC On Boot to Enabled and upload again.");
#endif
  Serial.printf("Photo page: Wi-Fi %s, password %s, then http://%s\n", WIFI_NAME,
                wifiPassword.c_str(), WiFi.softAPIP().toString().c_str());
}

// ---------- Main ----------
void setup() {
#if ARDUINO_USB_CDC_ON_BOOT && ARDUINO_USB_MODE
  Serial.setTxBufferSize(4096);    // pictures are tens of kilobytes
#endif
  Serial.begin(115200);
  Link.begin(115200, SERIAL_8N1, PIN_LINK_RX, PIN_LINK_TX);
  delay(500);
  Serial.println("\nEcoPulse camera. Commands: p, m, n = test answers, a = real, i = information");
  cameraOk = startCamera();
  startWeb();
  startVision();                   // after the Wi-Fi, which needs internal memory
  printInfo();
}

void loop() {
  static String line;
  while (Link.available()) {
    char c = Link.read();
    if (c != '\n') { if (line.length() < 20) line += c; continue; }
    line.trim();
    // endsWith: the first bytes after power-up can be noise
    if (line.endsWith("SNAP")) answerSnap();
    else if (line.endsWith("PING")) Link.print(cameraOk ? "READY\n" : "NOCAM\n");
    line = "";
  }
  static String usbLine;           // the Pi sends capital words, a person sends one small letter
  while (Serial.available()) {
    char c = Serial.read();
    if (c >= 'A' && c <= 'Z') { if (usbLine.length() < 20) usbLine += c; continue; }
    if (c == '\n') {
      if (usbLine.endsWith("PHOTO")) sendPhoto();
      else if (usbLine.endsWith("PING")) Serial.print(cameraOk ? "READY\n" : "NOCAM\n");
      usbLine = "";
      continue;
    }
    if (c == 'p') forced = AN_PLASTIC;
    else if (c == 'm') forced = AN_METAL;
    else if (c == 'n') forced = AN_NONE;
    else if (c == 'a') forced = AN_REAL;
    else if (c != 'i') continue;
    printInfo();
  }
  web.handleClient();
  delay(2);
}
