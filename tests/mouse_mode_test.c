#include "mouse_mode.h"

#include <assert.h>
#include <stdio.h>

static enum mouse_action gesture(struct mouse_mode *mode, uint32_t start, uint32_t duration)
{
    bool usb = mode->usb_available;
    uint32_t release = start + duration;
    assert(mouse_mode_update(mode, usb, true, start) == MOUSE_IDLE);
    assert(mouse_mode_update(mode, usb, true, start + MOUSE_DEBOUNCE_MS) == MOUSE_IDLE);
    assert(mouse_mode_update(mode, usb, true, release - 1) == MOUSE_IDLE);
    assert(mouse_mode_update(mode, usb, false, release) == MOUSE_IDLE);
    return mouse_mode_update(mode, usb, false, release + MOUSE_DEBOUNCE_MS);
}

static void usb_has_priority_at_start_and_on_attach(void)
{
    struct mouse_mode wired = mouse_mode_init(true);
    assert(wired.target == MOUSE_USB);
    struct mouse_mode mode = mouse_mode_init(false);
    assert(mode.target == MOUSE_LIGHTSPEED);
    assert(mouse_mode_update(&mode, true, false, 100) == MOUSE_SELECT_TRANSPORT);
    assert(mode.target == MOUSE_USB);
    assert(mouse_mode_update(&mode, false, false, 200) == MOUSE_SELECT_TRANSPORT);
    assert(mode.target == MOUSE_LIGHTSPEED);
}

static void short_press_and_long_release_have_distinct_actions(void)
{
    struct mouse_mode mode = mouse_mode_init(false);
    assert(gesture(&mode, 0, MOUSE_LONG_PRESS_MS - 1) == MOUSE_CYCLE_DPI);
    assert(mode.target == MOUSE_LIGHTSPEED);
    assert(gesture(&mode, 1000, MOUSE_LONG_PRESS_MS) == MOUSE_SELECT_TRANSPORT);
    assert(mode.target == MOUSE_BLUETOOTH_LE);
    assert(mouse_mode_update(&mode, false, false, 1900) == MOUSE_IDLE);
    assert(gesture(&mode, 2000, 5000) == MOUSE_SELECT_TRANSPORT);
    assert(mode.target == MOUSE_LIGHTSPEED);
}

static void wired_override_lasts_until_the_next_data_connection(void)
{
    struct mouse_mode mode = mouse_mode_init(true);
    assert(gesture(&mode, 0, 1000) == MOUSE_SELECT_TRANSPORT);
    assert(mode.target == MOUSE_BLUETOOTH_LE);
    assert(mouse_mode_update(&mode, true, false, 1500) == MOUSE_IDLE);
    assert(mode.target == MOUSE_BLUETOOTH_LE);
    assert(gesture(&mode, 2000, 1000) == MOUSE_SELECT_TRANSPORT);
    assert(mode.target == MOUSE_LIGHTSPEED);
    assert(gesture(&mode, 4000, 1000) == MOUSE_SELECT_TRANSPORT);
    assert(mode.target == MOUSE_USB);
    assert(gesture(&mode, 6000, 1000) == MOUSE_SELECT_TRANSPORT);
    assert(mouse_mode_update(&mode, false, false, 7500) == MOUSE_IDLE);
    assert(mode.target == MOUSE_BLUETOOTH_LE);
    assert(mouse_mode_update(&mode, true, false, 8000) == MOUSE_SELECT_TRANSPORT);
    assert(mode.target == MOUSE_USB);
    assert(mouse_mode_update(&mode, false, false, 8500) == MOUSE_SELECT_TRANSPORT);
    assert(mode.target == MOUSE_BLUETOOTH_LE);
}

static void bounce_and_repeated_samples_do_not_trigger_extra_actions(void)
{
    struct mouse_mode mode = mouse_mode_init(false);
    assert(mouse_mode_update(&mode, false, true, 0) == MOUSE_IDLE);
    assert(mouse_mode_update(&mode, false, false, 4) == MOUSE_IDLE);
    assert(mouse_mode_update(&mode, false, false, 30) == MOUSE_IDLE);
    assert(mouse_mode_update(&mode, false, true, 100) == MOUSE_IDLE);
    assert(mouse_mode_update(&mode, false, true, 120) == MOUSE_IDLE);
    assert(mouse_mode_update(&mode, false, false, 1100) == MOUSE_IDLE);
    assert(mouse_mode_update(&mode, false, true, 1104) == MOUSE_IDLE);
    assert(mouse_mode_update(&mode, false, false, 1108) == MOUSE_IDLE);
    assert(mouse_mode_update(&mode, false, false, 1122) == MOUSE_IDLE);
    assert(mouse_mode_update(&mode, false, false, 1123) == MOUSE_SELECT_TRANSPORT);
    assert(mouse_mode_update(&mode, false, false, 1150) == MOUSE_IDLE);
    assert(mode.target == MOUSE_BLUETOOTH_LE);
}

static void usb_attach_during_a_hold_wins_over_that_gesture(void)
{
    struct mouse_mode mode = mouse_mode_init(false);
    assert(mouse_mode_update(&mode, false, true, 0) == MOUSE_IDLE);
    assert(mouse_mode_update(&mode, false, true, 80) == MOUSE_IDLE);
    assert(mouse_mode_update(&mode, true, true, 900) == MOUSE_SELECT_TRANSPORT);
    assert(mouse_mode_update(&mode, true, false, 1000) == MOUSE_IDLE);
    assert(mouse_mode_update(&mode, true, false, 1100) == MOUSE_IDLE);
    assert(mode.target == MOUSE_USB);
    assert(gesture(&mode, 1500, 900) == MOUSE_SELECT_TRANSPORT);
    assert(mode.target == MOUSE_BLUETOOTH_LE);
}

static void clock_wrap_preserves_hold_duration(void)
{
    struct mouse_mode mode = mouse_mode_init(false);
    assert(gesture(&mode, UINT32_MAX - 400, 800) == MOUSE_SELECT_TRANSPORT);
    assert(mode.target == MOUSE_BLUETOOTH_LE);
}

int main(void)
{
    usb_has_priority_at_start_and_on_attach();
    short_press_and_long_release_have_distinct_actions();
    wired_override_lasts_until_the_next_data_connection();
    bounce_and_repeated_samples_do_not_trigger_extra_actions();
    usb_attach_during_a_hold_wins_over_that_gesture();
    clock_wrap_preserves_hold_duration();
    puts("Mouse mode tests passed.");
    return 0;
}
