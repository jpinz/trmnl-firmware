#if defined(BOARD_AUTHOR_CLOCK_AC02A)
#include <Arduino.h>
#include <author_crown_wheel.h>
#include <config.h>
#include <globals.h>
#include <trmnl_log.h>

#include "driver/rtc_io.h"

// The wheel rests with both lines high or both low; each click flips both. The line that changes first
// gives the direction: GPIO1 first is clockwise, GPIO2 first is counter-clockwise.
static const uint64_t WHEEL_MASK = (1ULL << CROWN_ENC_A_PIN) | (1ULL << CROWN_ENC_B_PIN);
static const uint32_t WHEEL_SETTLE_MS = 500;

bool author_wheel_handle_wake(esp_sleep_wakeup_cause_t reason) {
  if (reason != ESP_SLEEP_WAKEUP_EXT1) return false;
  const uint64_t pins = esp_sleep_get_ext1_wakeup_status() & WHEEL_MASK;
  if (pins == (1ULL << CROWN_ENC_A_PIN)) {
    Log_info("Crown wheel turned clockwise - fetching the next screen");
  } else if (pins == (1ULL << CROWN_ENC_B_PIN)) {
    Log_info("Crown wheel turned counter-clockwise - asking for the previous screen");
    special_function = SF_REWIND;
    special_function_chosen = true;
  } else {
    Log_info("Crown wheel wake without a clear direction (0x%llx) - fetching the next screen", pins);
  }
  return true;
}

static uint8_t read_wheel(void) {
  return (digitalRead(CROWN_ENC_A_PIN) ? 2 : 0) | (digitalRead(CROWN_ENC_B_PIN) ? 1 : 0);
}

void author_wheel_arm_wakeup(void) {
  pinMode(CROWN_ENC_A_PIN, INPUT_PULLUP);
  pinMode(CROWN_ENC_B_PIN, INPUT_PULLUP);
  uint8_t state = read_wheel();
  const uint32_t start = millis();
  while (state != 0 && state != 3 && millis() - start < WHEEL_SETTLE_MS) {
    delay(10);
    state = read_wheel();
  }
  if (state != 0 && state != 3) {
    Log_info("Crown wheel stopped between clicks (%u); only the crown press and timer wake", state);
    return;
  }
  for (gpio_num_t pin : {(gpio_num_t)CROWN_ENC_A_PIN, (gpio_num_t)CROWN_ENC_B_PIN}) {
    rtc_gpio_pullup_en(pin);
    rtc_gpio_pulldown_dis(pin);
  }
  const esp_sleep_ext1_wakeup_mode_t mode = state == 3 ? ESP_EXT1_WAKEUP_ANY_LOW : ESP_EXT1_WAKEUP_ANY_HIGH;
  esp_err_t err = esp_sleep_enable_ext1_wakeup_io(WHEEL_MASK, mode);
  if (err != ESP_OK) Log_error("Crown wheel wake setup failed (%d)", err);
}
#endif
