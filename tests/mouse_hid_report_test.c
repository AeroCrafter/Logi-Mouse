#include "mouse_hid_report.h"

#include <assert.h>
#include <stdio.h>
#include <string.h>

static void encodes_five_buttons_and_signed_motion_little_endian(void)
{
    uint8_t report[MOUSE_HID_REPORT_SIZE];
    const uint8_t expected[] = {0x15, 0xcd, 0xab, 0x34, 0x12, 0xfd};

    mouse_hid_encode(report, 0xf5, -21555, 4660, -3);
    assert(memcmp(report, expected, sizeof(report)) == 0);
}

static void encodes_released_buttons_and_zero_motion(void)
{
    uint8_t report[MOUSE_HID_REPORT_SIZE];
    const uint8_t expected[MOUSE_HID_REPORT_SIZE] = {0};

    mouse_hid_encode(report, 0, 0, 0, 0);
    assert(memcmp(report, expected, sizeof(report)) == 0);
}

static void clamps_boot_motion_to_eight_bits_and_three_buttons(void)
{
    uint8_t report[MOUSE_HID_BOOT_REPORT_SIZE];
    const uint8_t expected[] = {0x05, 0x80, 0x7f};

    mouse_hid_encode_boot(report, 0x1d, -300, 500);
    assert(memcmp(report, expected, sizeof(report)) == 0);
}

int main(void)
{
    encodes_five_buttons_and_signed_motion_little_endian();
    encodes_released_buttons_and_zero_motion();
    clamps_boot_motion_to_eight_bits_and_three_buttons();
    puts("Mouse HID report tests passed.");
    return 0;
}
