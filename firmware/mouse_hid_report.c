#include "mouse_hid_report.h"

const uint8_t mouse_hid_report_map[] = {
    0x05, 0x01,        /* Generic Desktop */
    0x09, 0x02,        /* Mouse */
    0xa1, 0x01,        /* Application collection */
    0x09, 0x01,        /* Pointer */
    0xa1, 0x00,        /* Physical collection */
    0x05, 0x09,        /* Button page */
    0x19, 0x01,        /* First button */
    0x29, 0x05,        /* Last button */
    0x15, 0x00,        /* Logical minimum 0 */
    0x25, 0x01,        /* Logical maximum 1 */
    0x75, 0x01,        /* One bit per button */
    0x95, 0x05,        /* Five buttons */
    0x81, 0x02,        /* Data, variable, absolute */
    0x75, 0x03,        /* Three padding bits */
    0x95, 0x01,        /* One padding field */
    0x81, 0x03,        /* Constant padding */
    0x05, 0x01,        /* Generic Desktop */
    0x09, 0x30,        /* X */
    0x09, 0x31,        /* Y */
    0x16, 0x00, 0x80,  /* Logical minimum -32768 */
    0x26, 0xff, 0x7f,  /* Logical maximum 32767 */
    0x75, 0x10,        /* 16 bits per axis */
    0x95, 0x02,        /* Two axes */
    0x81, 0x06,        /* Data, variable, relative */
    0x09, 0x38,        /* Vertical wheel */
    0x15, 0x80,        /* Logical minimum -128 */
    0x25, 0x7f,        /* Logical maximum 127 */
    0x75, 0x08,        /* 8 bits */
    0x95, 0x01,        /* One wheel */
    0x81, 0x06,        /* Data, variable, relative */
    0xc0,              /* End physical collection */
    0xc0,              /* End application collection */
};

const size_t mouse_hid_report_map_size = sizeof(mouse_hid_report_map);

void mouse_hid_encode(uint8_t report[MOUSE_HID_REPORT_SIZE], uint8_t buttons,
                      int16_t x, int16_t y, int8_t wheel)
{
    uint16_t encoded_x = (uint16_t)x;
    uint16_t encoded_y = (uint16_t)y;
    report[0] = buttons & 0x1f;
    report[1] = (uint8_t)encoded_x;
    report[2] = (uint8_t)(encoded_x >> 8);
    report[3] = (uint8_t)encoded_y;
    report[4] = (uint8_t)(encoded_y >> 8);
    report[5] = (uint8_t)wheel;
}

static uint8_t boot_axis(int16_t delta)
{
    if (delta > INT8_MAX)
        delta = INT8_MAX;
    if (delta < INT8_MIN)
        delta = INT8_MIN;
    return (uint8_t)delta;
}

void mouse_hid_encode_boot(uint8_t report[MOUSE_HID_BOOT_REPORT_SIZE], uint8_t buttons,
                           int16_t x, int16_t y)
{
    report[0] = buttons & 0x07;
    report[1] = boot_axis(x);
    report[2] = boot_axis(y);
}
