#pragma once

#if defined(BOARD_AUTHOR_CLOCK_AC02A)
#include <esp_sleep.h>

// Handles a crown-wheel wake: clockwise fetches the next screen, counter-clockwise asks the server
// for the previous one. Returns true when the wheel, not the crown press, woke the device.
bool author_wheel_handle_wake(esp_sleep_wakeup_cause_t reason);

// Arms deep-sleep wake on the next crown-wheel click, from whichever detent the wheel rests in
void author_wheel_arm_wakeup(void);
#endif
