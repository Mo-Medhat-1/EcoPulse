// Stands in for the ESP32-S3-CAM board. Answers "SNAP\n" after 400 ms with
// "PLASTIC,0.93", "METAL,0.93" or "NONE,0.00". The protocol is ASSUMED.
#include "wokwi-api.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef struct {
  uart_dev_t uart;
  timer_t timer;
  uint32_t sees, confidence;
  char in[16];
  uint32_t len;
  char out[32];
} chip_state_t;

static void on_rx(void *user_data, uint8_t byte) {
  chip_state_t *c = user_data;
  if (byte != '\n') {
    if (c->len < sizeof(c->in) - 1) c->in[c->len++] = (char)byte;
    return;
  }
  c->in[c->len] = 0;
  c->len = 0;
  if (strstr(c->in, "SNAP")) timer_start(c->timer, 400000, false);
}

static void on_timer(void *user_data) {
  chip_state_t *c = user_data;
  uint32_t sees = attr_read(c->sees), pct = attr_read(c->confidence);
  if (sees == 3) { printf("camera: staying silent\n"); return; }
  if (sees == 0) pct = 0;
  int n = snprintf(c->out, sizeof(c->out), "%s,%d.%02d\n",
                   sees == 1 ? "PLASTIC" : sees == 2 ? "METAL" : "NONE",
                   (int)(pct / 100), (int)(pct % 100));
  uart_write(c->uart, (uint8_t *)c->out, (uint32_t)n);
}

void chip_init(void) {
  chip_state_t *c = calloc(1, sizeof(chip_state_t));
  c->sees = attr_init("sees", 1);
  c->confidence = attr_init("confidence", 93);
  const timer_config_t t = { .callback = on_timer, .user_data = c };
  c->timer = timer_init(&t);
  const uart_config_t u = {
    .rx = pin_init("RX", INPUT), .tx = pin_init("TX", INPUT_PULLUP),
    .baud_rate = 115200, .rx_data = on_rx, .user_data = c,
  };
  c->uart = uart_init(&u);
}
