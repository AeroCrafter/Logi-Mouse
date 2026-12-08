# /// script
# requires-python = ">=3.10"
# dependencies = ["hidapi==0.16.0"]
# ///
"""Read G304 X HID++ operating settings or check its LIGHTSPEED receiver."""

import argparse
from binascii import crc_hqx
import ctypes
import json
import secrets
import sys
import time
from functools import partial


class HidppError(OSError):
    def __init__(self, code, frame):
        super().__init__(f"HID++ error 0x{code:02X} for {frame[2:4].hex()}")
        self.code = code


def u16(data, offset):
    return int.from_bytes(data[offset:offset + 2], "big")


def transport_ids(info):
    mask = u16(info, 5)
    names = ("Bluetooth Classic", "Bluetooth LE", "2.4 GHz", "USB")
    ids = {}
    offset = 7
    for bit in range(16):
        if mask & (1 << bit):
            if offset + 2 > 13:
                raise ValueError("Transport count exceeds the three HID++ model ID slots")
            name = names[bit] if bit < len(names) else f"Transport bit {bit}"
            ids[name] = f"{u16(info, offset):04X}"
            offset += 2
    return ids


def firmware_label(info):
    prefix = info[1:4].rstrip(b"\0").decode("ascii", errors="replace")
    return f"{prefix} {info[4]:02X}.{info[5]:02X}.B{u16(info, 6):04X}"


def single_dpi_range(data):
    """Recognize the single min/step/max descriptor used by this firmware."""
    if len(data) != 16 or any(data[:3]) or any(data[9:]):
        return None
    low, step_word, high = (u16(data, offset) for offset in (3, 5, 7))
    step = step_word & 0x1FFF
    if step_word >> 13 == 7 and step and 0 < low <= high and (high - low) % step == 0:
        return {"min": low, "max": high, "step": step}
    return None


def exchange(device, frame, *, need=1):
    if device.write(frame) != len(frame):
        raise OSError("Incomplete HID++ query")
    deadline = time.monotonic() + 1.5
    while (remaining := deadline - time.monotonic()) > 0:
        reply = bytes(device.read(20, max(1, int(remaining * 1000))))
        if not reply:
            break
        if (reply[0], len(reply)) not in ((0x10, 7), (0x11, 20)) or reply[1] != frame[1]:
            continue
        if reply[2] in (0x8F, 0xFF) and reply[3:5] == frame[2:4]:
            raise HidppError(reply[5], frame)
        if reply[2:4] == frame[2:4]:
            if len(reply) - 4 < need:
                raise OSError(f"Truncated HID++ reply for {frame[2:4].hex()}")
            return reply[4:]
    raise TimeoutError(f"No HID++ reply for {frame[2:4].hex()}")


def read_reply(device, software_id, index, function, params=b"", *, need=1, address=0xFF):
    # Address FF is direct USB. A paired slot uses a short HID++ ping.
    report, size = (0x11, 16) if address == 0xFF else (0x10, 3)
    header = bytes((report, address, index, function << 4 | software_id))
    return exchange(device, header + params.ljust(size, b"\0"), need=need)


def read_battery(read):
    capabilities = read(0, need=2)
    status = read(1, need=3)
    states = ("discharging", "charging", "nearly full", "full", "slow charge",
              "invalid battery", "thermal error", "charging error")
    return {
        "percent": status[0] if capabilities[1] & 2 else None,
        "state": states[status[2]] if status[2] < len(states) else f"0x{status[2]:02X}",
    }


def read_dpi(read):
    capabilities = read(1, need=3)
    params = read(5, need=9)
    dpi = {"x": u16(params, 1) or u16(params, 3), "default_x": u16(params, 3)}
    if capabilities[2] & 1:
        dpi.update(y=u16(params, 5) or u16(params, 7), default_y=u16(params, 7))
    dpi_range = single_dpi_range(read(2, need=16))
    if dpi_range:
        dpi["x_range"] = dpi_range
    return dpi


def read_rate(read):
    rates = (125, 250, 500, 1000, 2000, 4000, 8000)
    mask = u16(read(1, need=2), 0)
    index = read(2)[0]  # Connection type 0 is wired.
    return {
        "current_hz": rates[index] if index < len(rates) else None,
        "supported_hz": [rate for bit, rate in enumerate(rates) if mask & (1 << bit)],
    }


def read_profiles(read):
    description = read(0, need=6)
    mode = read(2)[0]
    return {
        "format": description[1], "slots": description[3], "buttons": description[5],
        "mode": {1: "onboard", 2: "host"}.get(mode, f"0x{mode:02X}"),
    }


def read_profile_sector(read, sector, size):
    data = bytearray()
    for offset in range(0, size, 16):
        start = min(offset, size - 16)
        params = sector.to_bytes(2, "big") + start.to_bytes(2, "big")
        block = read(5, params, need=16)
        overlap = offset - start
        if block[:overlap] != data[start:offset]:
            raise OSError(f"Profile sector {sector:04X} changed during reading")
        data.extend(block[overlap:])
    return bytes(data)


def backup_profiles(read):
    layout = read(0, need=10)
    stored_count, factory_count = layout[6], layout[4]
    size = u16(layout, 7)
    if layout[0] != 1 or layout[1] != 7 or not stored_count or size < 16:
        raise OSError("Expected G304 X format 7 onboard profile memory")

    active = u16(read(4, need=2), 0)
    stored = {}
    for sector in range(stored_count):
        data = read_profile_sector(read, sector, size)
        crc_valid = None if data == b"\xff" * size else crc_hqx(data[:-2], 0xFFFF) == u16(data, size - 2)
        stored[f"{sector:04X}"] = {"hex": data.hex(), "crc_valid": crc_valid}

    factory = {}
    if factory_count:
        for sector in range(0x100, 0x101 + factory_count):
            factory[f"{sector:04X}"] = read_profile_sector(read, sector, size).hex()

    return {
        "profile_format": layout[1],
        "sector_size": size,
        "active_profile_sector": f"{active:04X}",
        "stored_sectors": stored,
        "factory_sectors": factory,
    }


def read_protocol(query):
    tag = secrets.token_bytes(1)
    ping = query(0, 1, b"\0\0" + tag, need=3)
    if ping[2:3] != tag:
        raise OSError("HID++ ping echo did not match")
    return f"{ping[0]}.{ping[1]}"


def inventory(query, *, include_profile_backup=False):
    protocol = read_protocol(query)
    feature_set = query(0, 0, b"\x00\x01")[0]
    if not feature_set:
        raise OSError("Feature Set unavailable")
    count = query(feature_set, 0)[0]
    features = {}
    for index in range(1, count + 1):
        item = query(feature_set, 1, bytes([index]), need=4)
        features[u16(item, 0)] = (index, item[3])

    if 0x0003 not in features or features[0x0003][1] < 1:
        raise OSError("Device Information with transport capabilities unavailable")
    read_info = partial(query, features[0x0003][0])
    info = read_info(0, need=13)
    firmware = []
    for entity in range(info[0]):
        record = read_info(1, bytes([entity]), need=11)
        kind = record[0] & 0x0F
        if kind in (0, 1):
            firmware.append({"kind": ("application", "bootloader")[kind],
                             "version": firmware_label(record), "active": bool(record[8] & 1),
                             "transport_product_id": f"{u16(record, 9):04X}"})

    result = {
        "hidpp": protocol, "feature_count_excluding_root": count,
        "transport_mask": f"0x{u16(info, 5):04X}", "transport_model_ids": transport_ids(info),
        "firmware": firmware, "dfu_control_00c3_version": features.get(0x00C3, (0, None))[1],
    }
    for feature, name, reader in ((0x1004, "battery", read_battery), (0x2202, "dpi", read_dpi),
                                  (0x8061, "wired_report_rate", read_rate),
                                  (0x8100, "profiles", read_profiles)):
        if feature in features:
            try:
                result[name] = reader(partial(query, features[feature][0]))
            except OSError as error:
                result[name] = {"read_error": str(error)}
    if include_profile_backup:
        if 0x8100 not in features:
            raise OSError("Onboard Profiles unavailable")
        result["profile_backup"] = backup_profiles(partial(query, features[0x8100][0]))
    return result


def receiver_inventory(device):
    # HID++ 1.0 read commands for connection state and slot 1 pairing information.
    count = exchange(device, bytes.fromhex("10 FF 81 02 00 00 00"), need=2)[1]
    result = {"paired_device_count": count, "paired_wireless_model_id": None, "wireless_hidpp": None}
    if not count:
        return result
    if count != 1:
        raise OSError(f"Expected a one-slot LIGHTSPEED receiver, got {count} paired devices")
    slot = exchange(device, bytes.fromhex("10 FF 83 B5 20 00 00"), need=5)
    if slot[0] != 0x20:
        raise OSError("Receiver did not return slot 1 pairing information")
    wpid = slot[3:5].hex().upper()
    result["paired_wireless_model_id"] = wpid
    if wpid != "40BC":
        return result
    try:
        result["wireless_hidpp"] = read_protocol(
            partial(read_reply, device, secrets.randbelow(15) + 1, address=1)
        )
    except HidppError as error:
        if error.code != 0x08:  # Receiver cannot reach its paired device.
            raise
    except TimeoutError:
        pass
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--receiver", action="store_true",
                        help="check the C547 LIGHTSPEED receiver and its paired G304 X slot")
    action.add_argument("--backup-profiles", action="store_true",
                        help="include the contents of the onboard and factory profile sectors")
    args = parser.parse_args()

    import hid

    if sys.platform == "darwin":
        # hidapi's default on macOS can seize an interface. Use shared access.
        library = ctypes.CDLL(hid.__file__)
        library.hid_darwin_set_open_exclusive.argtypes = [ctypes.c_int]
        library.hid_darwin_set_open_exclusive.restype = None
        library.hid_darwin_set_open_exclusive(0)

    pid = 0xC547 if args.receiver else 0xC0A7
    target = "LIGHTSPEED receiver" if args.receiver else "wired G304 X"
    interfaces = {row["path"]: row for row in hid.enumerate(0x046D, pid)
                  if row["usage_page"] == 0xFF00 and row["usage"] == 1}
    if len(interfaces) != 1:
        raise OSError(f"Expected one {target} vendor interface, found {len(interfaces)}")
    path, row = interfaces.popitem()
    device = hid.device()
    device.open_path(path)
    try:
        if args.receiver:
            result = receiver_inventory(device)
        else:
            result = inventory(partial(read_reply, device, secrets.randbelow(15) + 1),
                               include_profile_backup=args.backup_profiles)
    finally:
        device.close()
    print(json.dumps({"product": row["product_string"], "usb_vid_pid": f"046D:{pid:04X}",
                      "usb_bcd_device": f"0x{row['release_number']:04X}", **result}, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, ImportError) as error:
        sys.exit(str(error))
