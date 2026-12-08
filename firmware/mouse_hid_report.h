#ifndef MOUSE_HID_REPORT_H
#define MOUSE_HID_REPORT_H

#include <stddef.h>
#include <stdint.h>

enum { MOUSE_HID_REPORT_SIZE = 6, MOUSE_HID_BOOT_REPORT_SIZE = 3 };

extern const uint8_t mouse_hid_report_map[];
extern const size_t mouse_hid_report_map_size;

void mouse_hid_encode(uint8_t report[MOUSE_HID_REPORT_SIZE], uint8_t buttons,
                      int16_t x, int16_t y, int8_t wheel);
void mouse_hid_encode_boot(uint8_t report[MOUSE_HID_BOOT_REPORT_SIZE], uint8_t buttons,
                           int16_t x, int16_t y);

#endif
