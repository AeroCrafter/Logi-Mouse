import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import inspect_mouse as probe


class InventoryTest(unittest.TestCase):
    def test_wireless_and_usb_ids_follow_set_bits_in_transport_order(self):
        payload = bytes.fromhex("03 11 22 33 44 00 0c 40 bc c0 a7 00 00 00 00 00")
        self.assertEqual(probe.transport_ids(payload), {"2.4 GHz": "40BC", "USB": "C0A7"})
        ble_and_usb = bytes.fromhex("03 11 22 33 44 00 0a b0 01 c0 a7 00 00 00 00 00")
        self.assertEqual(probe.transport_ids(ble_and_usb), {"Bluetooth LE": "B001", "USB": "C0A7"})

    def test_firmware_uses_packed_decimal_not_binary_integer(self):
        payload = bytes.fromhex("00 4d 50 4d 40 00 00 07 01").ljust(16, b"\x00")
        self.assertEqual(probe.firmware_label(payload), "MPM 40.00.B0007")

    def test_mouse_advertises_one_contiguous_dpi_range(self):
        payload = bytes.fromhex("00 00 00 00 64 e0 32 61 a8 00 00 00 00 00 00 00")
        self.assertEqual(probe.single_dpi_range(payload), {"min": 100, "max": 25000, "step": 50})
        self.assertIsNone(probe.single_dpi_range(bytes(16)))
        other_layout = payload[:9] + b"\x64" + payload[10:]
        self.assertIsNone(probe.single_dpi_range(other_layout))


if __name__ == "__main__":
    unittest.main()
