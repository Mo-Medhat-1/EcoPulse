// Simulated EcoPulse mechanics: counts STEP pulses, moves a virtual shutter
// (0..90 deg) and cradle (-75..+75 deg), and works the limit switches.
// Travel and ratios follow docs/spec.md. Switch windows and fall time are ASSUMED.
#include "wokwi-api.h"
#include <stdio.h>
#include <stdlib.h>

#define SHUT_UDEG 225000   // 1/8 step, direct drive: 0.225 deg
#define TILT_UDEG 75000    // 1/8 step through 20T:60T: 0.075 deg
#define DEG 1000000
#define TICK_US 5000
#define FALL_UDEG (90 * DEG / 100)  // unpowered shutter falls 90 deg in 0.5 s

typedef struct {
  pin_t shut_step, shut_dir, tilt_step, tilt_dir, en, vmot;
  pin_t sw_closed, sw_open, sw_home, sw_ends;
  timer_t timer;
  uint32_t fault;
  int32_t shut, tilt;      // micro-degrees; tilt < 0 is left (plastic)
  int32_t last_shut, last_tilt;
  uint32_t still;
} chip_state_t;

static int powered(chip_state_t *c) { return !pin_read(c->en) && pin_read(c->vmot); }

static void update(chip_state_t *c) {
  int32_t a = c->tilt < 0 ? -c->tilt : c->tilt;
  int cut = attr_read(c->fault) == 2;
  pin_write(c->sw_closed, c->shut <= 2 * DEG ? LOW : HIGH);
  pin_write(c->sw_open, c->shut >= 88 * DEG ? LOW : HIGH);
  pin_write(c->sw_home, a <= 4 * DEG ? LOW : HIGH);
  pin_write(c->sw_ends, a >= 74 * DEG || cut ? HIGH : LOW);
}

static void on_step(void *user_data, pin_t pin, uint32_t value) {
  chip_state_t *c = user_data;
  if (!powered(c)) return;
  if (pin == c->shut_step) {
    int32_t next = c->shut + (pin_read(c->shut_dir) ? SHUT_UDEG : -SHUT_UDEG);
    // "blocked" = something in the port: the flap cannot pass below 30 deg
    if (attr_read(c->fault) == 1 && c->shut >= 30 * DEG && next < 30 * DEG) return;
    if (next >= 0 && next <= 95 * DEG) c->shut = next;
  } else {
    if (attr_read(c->fault) == 3) return;
    int32_t next = c->tilt + (pin_read(c->tilt_dir) ? TILT_UDEG : -TILT_UDEG);
    if (next >= -80 * DEG && next <= 80 * DEG) c->tilt = next;
  }
  update(c);
}

static void on_tick(void *user_data) {
  chip_state_t *c = user_data;
  if (!powered(c) && c->shut > 0) {
    int32_t next = c->shut - FALL_UDEG;
    if (next < 0) next = 0;
    if (!(attr_read(c->fault) == 1 && c->shut >= 30 * DEG && next < 30 * DEG)) c->shut = next;
  }
  update(c);
  // report a position once it has been still for 0.2 s
  if (c->shut == c->last_shut && c->tilt == c->last_tilt) {
    if (c->still < 41 && ++c->still == 40)
      printf("shutter %d deg, cradle %d deg\n", (int)(c->shut / DEG), (int)(c->tilt / DEG));
  } else {
    c->still = 0;
  }
  c->last_shut = c->shut;
  c->last_tilt = c->tilt;
}

void chip_init(void) {
  chip_state_t *c = calloc(1, sizeof(chip_state_t));
  c->shut_step = pin_init("SHUT_STEP", INPUT_PULLDOWN);
  c->shut_dir = pin_init("SHUT_DIR", INPUT_PULLDOWN);
  c->tilt_step = pin_init("TILT_STEP", INPUT_PULLDOWN);
  c->tilt_dir = pin_init("TILT_DIR", INPUT_PULLDOWN);
  c->en = pin_init("EN", INPUT_PULLUP);
  c->vmot = pin_init("VMOT", INPUT_PULLDOWN);   // the emergency stop cuts this
  c->sw_closed = pin_init("SW_CLOSED", OUTPUT_HIGH);
  c->sw_open = pin_init("SW_OPEN", OUTPUT_HIGH);
  c->sw_home = pin_init("SW_HOME", OUTPUT_HIGH);
  c->sw_ends = pin_init("SW_ENDS", OUTPUT_LOW);
  c->fault = attr_init("fault", 0);
  // start off-centre so homing is visible: startLeft degrees to the left
  c->tilt = -(int32_t)attr_read(attr_init("startLeft", 20)) * DEG;

  const pin_watch_config_t watch = { .edge = RISING, .pin_change = on_step, .user_data = c };
  pin_watch(c->shut_step, &watch);
  pin_watch(c->tilt_step, &watch);
  const timer_config_t t = { .callback = on_tick, .user_data = c };
  c->timer = timer_init(&t);
  timer_start(c->timer, TICK_US, true);
  update(c);
}
