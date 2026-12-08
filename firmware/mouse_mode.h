#ifndef MOUSE_MODE_H
#define MOUSE_MODE_H

#include <stdbool.h>
#include <stdint.h>

enum mouse_transport {
    MOUSE_LIGHTSPEED,
    MOUSE_BLUETOOTH_LE,
    MOUSE_USB
};

enum mouse_action {
    MOUSE_IDLE,
    MOUSE_CYCLE_DPI,
    MOUSE_SELECT_TRANSPORT
};

enum { MOUSE_DEBOUNCE_MS = 15, MOUSE_LONG_PRESS_MS = 800 };

struct mouse_mode {
    enum mouse_transport target;
    enum mouse_transport last_wireless;
    bool usb_available;
    bool raw_down;
    bool stable_down;
    bool ignore_until_up;
    uint32_t raw_since_ms;
    uint32_t pressed_at_ms;
};

/* The caller starts the initial target, then acts on each returned action. */
struct mouse_mode mouse_mode_init(bool usb_available);

/* Poll a monotonic millisecond counter and the physical DPI button.
 * usb_available describes a USB data session, including while routing wirelessly.
 * target is a request to the transport driver, independent of link readiness. */
enum mouse_action mouse_mode_update(struct mouse_mode *mode, bool usb_available,
                                   bool dpi_down, uint32_t now_ms);

#endif
