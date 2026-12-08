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


class ReceiverInventoryTest(unittest.TestCase):
    class Receiver:
        def __init__(self, *, wireless_id="40BC", online=False, paired=True):
            self.wireless_id = bytes.fromhex(wireless_id)
            self.online = online
            self.paired = paired
            self.requests = []

        def write(self, report):
            self.requests.append(report)
            return len(report)

        def read(self, size, timeout):
            report = self.requests[-1]
            if report == bytes.fromhex("10 FF 81 02 00 00 00"):
                return bytes.fromhex("10 FF 81 02 00") + bytes((self.paired, 0))
            if report == bytes.fromhex("10 FF 83 B5 20 00 00"):
                return (bytes.fromhex("11 FF 83 B5 20 00 00")
                        + self.wireless_id).ljust(20, b"\0")
            if len(report) == 7 and report[:3] == bytes.fromhex("10 01 00") and report[3] >> 4 == 1:
                if self.online:
                    return report[:4] + bytes.fromhex("04 02") + report[6:7]
                return bytes.fromhex("10 01 8F 00") + report[3:4] + bytes.fromhex("08 00")
            raise AssertionError(f"Unexpected HID++ request {report.hex(' ')}")

    def test_paired_slot_without_a_reply_does_not_confirm_wireless(self):
        receiver = self.Receiver()
        self.assertEqual(probe.receiver_inventory(receiver), {
            "paired_device_count": 1, "paired_wireless_model_id": "40BC", "wireless_hidpp": None,
        })

    def test_reply_from_paired_mouse_confirms_the_wireless_link(self):
        receiver = self.Receiver(online=True)
        self.assertEqual(probe.receiver_inventory(receiver)["wireless_hidpp"], "4.2")

    def test_receiver_with_different_mouse_does_not_ping_its_slot(self):
        receiver = self.Receiver(wireless_id="40BD")
        info = probe.receiver_inventory(receiver)
        self.assertEqual(info["paired_wireless_model_id"], "40BD")
        self.assertIsNone(info["wireless_hidpp"])
        self.assertEqual(len(receiver.requests), 2)

    def test_unpaired_receiver_does_not_read_an_empty_slot(self):
        receiver = self.Receiver(paired=False)
        self.assertEqual(probe.receiver_inventory(receiver), {
            "paired_device_count": 0, "paired_wireless_model_id": None, "wireless_hidpp": None,
        })
        self.assertEqual(len(receiver.requests), 1)


if __name__ == "__main__":
    unittest.main()
