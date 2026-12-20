# Logitech G304 X LIGHTSPEED

On 8 December 2026 I read this mouse's HID++ information over USB through a dock. The stock firmware claims USB and LIGHTSPEED. The C module here handles the top DPI button: short press, long press, and USB priority. Bluetooth pairing and the three transports have not been brought up on this mouse yet.

## What the device reported

| Item | Reading |
| --- | --- |
| USB device | Logitech G304 X LIGHTSPEED, VID/PID `046D:C0A7`, USB 2.0 Full Speed |
| USB interfaces | mouse HID, keyboard/media HID, Logitech HID++ vendor interface |
| Application firmware | `MPM 40.00.B0007`, running |
| Bootloader | `BL2 67.00.B0007`, bootloader USB PID `ABE5` |
| HID++ | protocol 4.2, 29 features beyond the root, including `0x00C3` firmware update control v2 |
| Connectivity | `0x000C`, 2.4 GHz wireless model ID `40BC`, wired model ID `C0A7`, both classic and LE Bluetooth bits 0 |
| DPI | X/Y both 3200, sensor default 800, X range 100–25,000 in steps of 50 |
| Wired report rate | configured 1000 Hz; 125, 250, 500, 1000 selectable |
| Onboard profiles | enabled, 5 slots, format 7, 6 buttons |
| Battery | 99% and charging at the time of the query |

Logitech lists this model as MR0126: HERO 25K sensor, 290 mAh battery, 57 g. Six buttons means left, right, wheel press, two side buttons and the top DPI button, with a power switch underneath. [Logitech specs](https://support.logi.com/hc/zh-cn/articles/35613784992535) · [product page](https://www.logitechg.com/zh-cn/shop/p/g304x-lightspeed-wireless-gaming-mouse)

A teardown of the same model identifies the wireless controller as a Nordic nRF52833. Nordic's datasheet confirms Bluetooth LE, a 64 MHz Cortex-M4, 512 KB flash, 128 KB RAM and full-speed USB. The chip model comes from that teardown; what this USB session confirmed is the mouse model, the firmware versions, and the transports the firmware declares. [Teardown](https://www.cnbeta.com.tw/articles/tech/1544106.htm) · [nRF52833 specs](https://www.nordicsemi.com/Products/nRF52833) · [HID++ connectivity field](https://www.lekensteyn.nl/files/logitech/x0003_deviceinfo.html)

Logitech shipped 40.1.8 for the G304 X, whose notes mention a 25,600 DPI ceiling plus performance and stability fixes. This mouse still runs 40.0.7. [Release notes](https://support.logi.com/hc/zh-cn/articles/40270450396183-Logitech-G-HUB)

## LIGHTSPEED receiver

The dock exposes both the mouse (`046D:C0A7`) and a LIGHTSPEED receiver (`046D:C547`). The receiver's stored wireless model `40BC` matches what the mouse declares when plugged in. With the cable unplugged, the receiver got HID++ 4.2 replies back from the mouse. Plugging the cable back in re-enumerated the mouse on USB and the receiver's wireless query went unanswered. [Solaar receiver list](https://pwr-solaar.github.io/Solaar/devices/)

## DPI button behaviour

| Event | What the module returns |
| --- | --- |
| Short press and release | next DPI step |
| Held at least 800 ms, no USB data link, then released | toggle between LIGHTSPEED and Bluetooth LE |
| USB data link established | select USB |
| Cable in, long press and release | cycle USB → Bluetooth LE → LIGHTSPEED → USB and keep the manual choice |
| Cable pulled | back to the last wireless mode; stays there if already wireless; LIGHTSPEED on a cold start |

The [button module](firmware/mouse_mode.c) debounces for 15 ms. Nothing happens while a long press is held; the switch fires once on release. If the transport changes automatically during a hold, release and press again for a manual switch.

Board firmware should sample the physical DPI button on a timer, for example every 5 ms with `mouse_mode_update`. The function returns the target mode and the board driver performs the switch. `usb_available` means an established USB data session; charging alone doesn't trigger wired priority. While a wireless mode is selected the board should keep watching that connection, so the next unplug re-arms USB priority.

## Where adaptation stands

Logitech lists USB-C and LIGHTSPEED for the G304 X. The HID++ update control feature is present, but I haven't found a public path to load a custom application on this model, nor a recoverable board firmware project. Making the button module run on the stock board needs a board project that wires the DPI button, the HERO sensor, USB, BLE HID, and a LIGHTSPEED implementation compatible with the stock receiver. Nordic ships a BLE HID mouse sample; the board and receiver side still needs documentation. [Logitech connection guide](https://support.logi.com/hc/en-001/articles/36566654201239-How-to-connect-the-G304-X-G305-X-gaming-mouse-to-a-computer) · [Nordic BLE HID mouse sample](https://github.com/nrfconnect/sdk-nrf/tree/main/samples/bluetooth/peripheral_hids_mouse)

### USB update and board debugging

Device info reports application PID `C0A7` and bootloader PID `ABE5`. The running firmware lists only update control `0x00C3` v2, not the older unsigned `0x00C1`. Logitech's notes confirm G HUB can flash stock 40.1.8. Whether that path accepts a custom application is unproven here, and the stock firmware hasn't been read back. [HID++ feature IDs](https://github.com/pwr-Solaar/Solaar/blob/master/lib/logitech_receiver/hidpp20_constants.py)

Logitech's antenna report confirms MR0142 and the G304 X (MR0126) share hardware, with a ceramic antenna covering 2.4–2.4835 GHz. It gives no SWD pad layout. Programming the stock board over SWD needs a probe and pad identification first, then a check of debug access and whether the stock firmware can be backed up. [Antenna report, pp. 2–3](https://device.report/m/e7ac3582e80888e423a6976ba3d76893fdee8ce10f259776ae033d7ae3bb327a.pdf#page=2) · [Nordic external board debugging](https://docs.nordicsemi.com/r/bundle/ug_nrf52833_dk/page/ug/dk/ext_programming_support_p19.html)

### nRF52833 DK Bluetooth HID firmware

The [development board project](firmware/nrf52833-dk/Cargo.toml) runs the encrypted BLE HID service on Nordic S140 v7.2.0. Four buttons send left click, right motion, left motion and scroll up. The board reports a fixed battery level and keeps pairing in RAM until power is lost. The firmware describes five buttons, 16-bit X/Y motion and the wheel, and also provides a boot mouse report.

```sh
rustup target add thumbv7em-none-eabihf
make firmware-dk
```

The ELF lands in `build/nrf52833-dk/thumbv7em-none-eabihf/release/mouse-hid-dk`. It loads from `0x27000` without overlapping Nordic's stock S140 v7.2.0 flash ranges. The image uses the DK's pins and memory layout. Real Bluetooth pairing on the DK, and the G304 X board's HERO sensor, DPI button and stock receiver, still need hardware bring-up. [S140 download](https://www.nordicsemi.com/Products/Development-software/S140/Download)

## Re-checking a unit

These commands query the device through the vendor interface, opened shared on macOS.

```sh
uv run --script tools/inspect_mouse.py
uv run --script tools/inspect_mouse.py --receiver
uv run --script tools/inspect_mouse.py --backup-profiles
```

`--receiver` reads this C547 receiver's pairing data and asks the paired G304 X for its HID++ protocol version. A non-null `wireless_hidpp` means the wireless link answered at that moment; `null` means check `paired_wireless_model_id` for a pairing record instead.

`--backup-profiles` adds the onboard profile sectors readable through HID++ `0x8100`, the active slot, and the factory profile to the wired results. The JSON keeps raw sector contents and records CRC results for the sectors that were written. This captures profile settings only. The command writes JSON to standard output. Keep any saved output in the ignored `backups/` directory and omit raw device data from issues. [Onboard profile sector format](https://github.com/OpenMouse-Project/mouse-protocol/blob/main/docs/logitech-onboard-profiles.md)

`make check` runs the button-behaviour and protocol-decoding tests, and cross-compiles the button module as a Cortex-M4 relocatable object. The mouse itself still runs stock firmware.

## License

MIT
