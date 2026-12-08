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


class ProfileBackupTest(unittest.TestCase):
    def test_255_byte_sector_reads_tail_without_requesting_past_end(self):
        original = bytes(range(255))
        offsets = []

        def read(function, params, *, need):
            self.assertEqual(function, 5)
            self.assertEqual(need, 16)
            self.assertEqual(params[:2], b"\x00\x01")
            offset = probe.u16(params, 2)
            offsets.append(offset)
            return original[offset:offset + 16]

        self.assertEqual(probe.read_profile_sector(read, 1, 255), original)
        self.assertEqual(offsets, [*range(0, 240, 16), 239])

    def test_capture_distinguishes_writable_and_factory_profile_memory(self):
        descriptor = bytes.fromhex("01 07 01 01 01 06 02 00 FF 0A")
        stored = bytes.fromhex("000101ff").ljust(253, b"\xFF") + bytes.fromhex("68ce")
        blank = b"\xFF" * 255
        data = {0: stored, 1: blank, 0x100: bytes(255), 0x101: bytes(range(255))}

        def read(function, params=b"", *, need):
            if function == 0:
                return descriptor
            if function == 4:
                return b"\x00\x01"
            self.assertEqual(function, 5)
            sector = probe.u16(params, 0)
            offset = probe.u16(params, 2)
            return data[sector][offset:offset + need]

        snapshot = probe.backup_profiles(read)
        self.assertEqual(snapshot["active_profile_sector"], "0001")
        self.assertEqual(snapshot["sector_size"], 255)
        self.assertEqual(snapshot["stored_sectors"]["0000"]["hex"], stored.hex())
        self.assertTrue(snapshot["stored_sectors"]["0000"]["crc_valid"])
        self.assertIsNone(snapshot["stored_sectors"]["0001"]["crc_valid"])
        self.assertEqual(snapshot["factory_sectors"]["0101"], data[0x101].hex())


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
