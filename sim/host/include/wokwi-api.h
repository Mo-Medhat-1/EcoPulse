// The part of Wokwi's chip interface used by the two chips in sim/wokwi, for a PC build.
#pragma once
#include <stdbool.h>
#include <stdint.h>
#include <stdlib.h>
#include <sys/types.h>
#define timer_t wokwi_timer_t      // the system has its own timer_t
#ifdef __cplusplus
extern "C" {
#else
enum { LOW = 0, HIGH = 1, INPUT = 0, OUTPUT = 1, INPUT_PULLUP = 2 };
#endif
enum { RISING = 1, FALLING = 2, BOTH = 3, INPUT_PULLDOWN = 3, OUTPUT_LOW = 16, OUTPUT_HIGH = 17 };
typedef int32_t pin_t;
typedef uint32_t wokwi_timer_t, uart_dev_t;
typedef struct { void *user_data; uint32_t edge; void (*pin_change)(void *, pin_t, uint32_t); } pin_watch_config_t;
typedef struct { void *user_data; void (*callback)(void *); } timer_config_t;
typedef struct {
  void *user_data;
  pin_t rx, tx;
  uint32_t baud_rate;
  void (*rx_data)(void *, uint8_t);
  void (*write_done)(void *);
} uart_config_t;
pin_t pin_init(const char *name, uint32_t mode);
void pin_write(pin_t pin, uint32_t value);
uint32_t pin_read(pin_t pin);
bool pin_watch(pin_t pin, const pin_watch_config_t *config);
uint32_t attr_init(const char *name, uint32_t value);
uint32_t attr_read(uint32_t attr);
timer_t timer_init(const timer_config_t *config);
void timer_start(timer_t timer, uint32_t us, bool repeat);
uart_dev_t uart_init(const uart_config_t *config);
bool uart_write(uart_dev_t uart, uint8_t *data, uint32_t n);
#ifdef __cplusplus
}
#endif
