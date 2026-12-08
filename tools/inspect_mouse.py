# /// script
# requires-python = ">=3.10"
# dependencies = ["hidapi==0.16.0"]
# ///
"""Read the wired G304 X's advertised HID++ capabilities and operating settings."""

import ctypes
import json
import secrets
import sys
import time
from functools import partial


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


def read_reply(device, software_id, index, function, params=b"", *, need=1):
    # An HID output report carries the query. Only getter functions are used below.
    header = bytes((0x11, 0xFF, index, function << 4 | software_id))
    frame = header + params.ljust(16, b"\0")
    if device.write(frame) != len(frame):
        raise OSError("Incomplete HID++ query")
    deadline = time.monotonic() + 1.5
    while (remaining := deadline - time.monotonic()) > 0:
        reply = bytes(device.read(20, max(1, int(remaining * 1000))))
        if not reply:
            break
        if (reply[0], len(reply)) not in ((0x10, 7), (0x11, 20)) or reply[1] != 0xFF:
            continue
        if reply[2] == 0xFF and reply[3:5] == header[2:4]:
            raise OSError(f"HID++ error 0x{reply[5]:02X} for {index:02X}/{function:X}")
        if reply[2:4] == header[2:4]:
            if len(reply) - 4 < need:
                raise OSError(f"Truncated HID++ reply for {index:02X}/{function:X}")
            return reply[4:]
    raise TimeoutError(f"No HID++ reply for {index:02X}/{function:X}")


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


def inventory(query):
    tag = secrets.token_bytes(1)
    ping = query(0, 1, b"\0\0" + tag, need=3)
    if ping[2:3] != tag:
        raise OSError("HID++ ping echo did not match")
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
        record = read_info(1, bytes([entity]), need=9)
        kind = record[0] & 0x0F
        if kind in (0, 1):
            firmware.append({"kind": ("application", "bootloader")[kind],
                             "version": firmware_label(record), "active": bool(record[8] & 1)})

    result = {
        "hidpp": f"{ping[0]}.{ping[1]}", "feature_count_excluding_root": count,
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
    return result


def main():
    import hid

    if sys.platform == "darwin":
        # hidapi's default on macOS can seize an interface. Use shared access.
        library = ctypes.CDLL(hid.__file__)
        library.hid_darwin_set_open_exclusive.argtypes = [ctypes.c_int]
        library.hid_darwin_set_open_exclusive.restype = None
        library.hid_darwin_set_open_exclusive(0)

    interfaces = {row["path"]: row for row in hid.enumerate(0x046D, 0xC0A7)
                  if row["usage_page"] == 0xFF00 and row["usage"] == 1}
    if len(interfaces) != 1:
        raise OSError(f"Expected one wired G304 X vendor interface, found {len(interfaces)}")
    path, row = interfaces.popitem()
    device = hid.device()
    device.open_path(path)
    try:
        result = inventory(partial(read_reply, device, secrets.randbelow(15) + 1))
    finally:
        device.close()
    print(json.dumps({"product": row["product_string"], "usb_vid_pid": "046D:C0A7",
                      "usb_bcd_device": f"0x{row['release_number']:04X}", **result}, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, ImportError) as error:
        sys.exit(str(error))
