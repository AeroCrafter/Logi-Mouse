#include "mouse_mode.h"

struct mouse_mode mouse_mode_init(bool usb_available)
{
    return (struct mouse_mode){
        .target = usb_available ? MOUSE_USB : MOUSE_LIGHTSPEED,
        .last_wireless = MOUSE_LIGHTSPEED,
        .usb_available = usb_available
    };
}

static enum mouse_transport next_transport(const struct mouse_mode *mode)
{
    if (mode->target == MOUSE_BLUETOOTH_LE)
        return MOUSE_LIGHTSPEED;
    if (mode->target == MOUSE_LIGHTSPEED && mode->usb_available)
        return MOUSE_USB;
    return MOUSE_BLUETOOTH_LE;
}

enum mouse_action mouse_mode_update(struct mouse_mode *mode, bool usb_available,
                                   bool dpi_down, uint32_t now_ms)
{
    if (dpi_down != mode->raw_down) {
        mode->raw_down = dpi_down;
        mode->raw_since_ms = now_ms;
    }

    if (usb_available != mode->usb_available) {
        mode->usb_available = usb_available;
        if (usb_available || mode->target == MOUSE_USB) {
            mode->target = usb_available ? MOUSE_USB : mode->last_wireless;
            /* A press already in progress belongs to the previous connection. */
            mode->ignore_until_up = mode->stable_down || dpi_down;
            return MOUSE_SELECT_TRANSPORT;
        }
    }

    if (now_ms - mode->raw_since_ms < MOUSE_DEBOUNCE_MS)
        return MOUSE_IDLE;
    if (mode->ignore_until_up) {
        if (!dpi_down) {
            mode->stable_down = false;
            mode->ignore_until_up = false;
        }
        return MOUSE_IDLE;
    }
    if (dpi_down == mode->stable_down)
        return MOUSE_IDLE;

    mode->stable_down = dpi_down;
    if (dpi_down) {
        mode->pressed_at_ms = mode->raw_since_ms;
        return MOUSE_IDLE;
    }
    if (mode->raw_since_ms - mode->pressed_at_ms < MOUSE_LONG_PRESS_MS)
        return MOUSE_CYCLE_DPI;

    mode->target = next_transport(mode);
    if (mode->target != MOUSE_USB)
        mode->last_wireless = mode->target;
    return MOUSE_SELECT_TRANSPORT;
}
