# 罗技 G304 X LIGHTSPEED

2026 年 12 月 8 日，通过扩展坞上的 USB 数据线读取了这只鼠标的 HID++ 信息。原厂固件声明支持 USB 和 LIGHTSPEED。项目中的 C 模块实现顶部 DPI 键的短按、长按和 USB 优先规则。蓝牙配对和三种传输在这只鼠标上的联调仍待完成。

## 实机读数

| 项目 | 读取结果 |
| --- | --- |
| USB 设备 | Logitech G304 X LIGHTSPEED，VID/PID `046D:C0A7`，USB 2.0 Full Speed |
| USB 接口 | 鼠标 HID、键盘/媒体键 HID、罗技 HID++ 厂商接口 |
| 应用固件 | `MPM 40.00.B0007`，当前运行 |
| 引导程序 | `BL2 67.00.B0007`，报告的引导程序 USB PID 为 `ABE5` |
| HID++ | 协议 4.2，根功能以外共 29 项功能，含 `0x00C3` 固件更新控制 v2 |
| 连接能力 | `0x000C`，2.4 GHz 无线设备型号 ID `40BC`，有线型号 ID `C0A7`，经典蓝牙和低功耗蓝牙两位均为 0 |
| DPI | 当前 X/Y 均为 3200，传感器返回的默认值均为 800，X 轴可调范围 100–25,000，步进 50 |
| 有线回报率 | 配置值 1000 Hz，可选 125、250、500、1000 Hz |
| 板载配置 | 已启用，5 个配置槽，格式 7，6 个按键 |
| 电池 | 查询时为 99%，正在充电 |

罗技将此型号列为 MR0126，使用 HERO 25K 光学传感器、290 mAh 电池，标称重量 57 克。六个按键包括左右键、滚轮按压、两个侧键和顶部 DPI 键，底部另有电源开关。[罗技规格](https://support.logi.com/hc/zh-cn/articles/35613784992535) · [罗技产品页](https://www.logitechg.com/zh-cn/shop/p/g304x-lightspeed-wireless-gaming-mouse)

同型号拆解报告将无线主控识别为 Nordic nRF52833。Nordic 的规格确认该芯片支持 Bluetooth LE，具有 64 MHz Cortex-M4、512 KB Flash、128 KB RAM 和全速 USB。此处的芯片型号来自拆解样机，本次通过 USB 确认的是鼠标型号、固件版本和固件声明的传输能力。[同型号拆解报道](https://www.cnbeta.com.tw/articles/tech/1544106.htm) · [Nordic 芯片规格](https://www.nordicsemi.com/Products/nRF52833) · [HID++ 连接能力字段定义](https://www.lekensteyn.nl/files/logitech/x0003_deviceinfo.html)

罗技发布过 G304 X 的 40.1.8 固件，其变更说明列出 DPI 上限提高到 25,600，以及性能和稳定性改进。此次实机检测使用鼠标原有的 40.0.7 版本。[罗技固件更新说明](https://support.logi.com/hc/zh-cn/articles/40270450396183-Logitech-G-HUB)

## LIGHTSPEED 接收器

扩展坞同时枚举出鼠标本体 `046D:C0A7` 和 LIGHTSPEED 接收器 `046D:C547`。接收器记录的无线型号 `40BC` 与鼠标直连时声明的型号一致。拔掉鼠标的数据线后，接收器收到鼠标返回的 HID++ 4.2 响应。插回后，鼠标在 USB 上重新枚举，接收器的无线查询未收到响应。[Solaar 接收器清单](https://pwr-solaar.github.io/Solaar/devices/)

## DPI 键的行为

| 事件 | 模块返回的动作 |
| --- | --- |
| 短按并松开 | 切换到下一档 DPI |
| 无 USB 数据连接，按住至少 800 ms 再松开 | 在 LIGHTSPEED 和蓝牙 LE 之间切换 |
| 建立 USB 数据连接 | 自动选择 USB |
| 保持插线，长按并松开 | 按 USB → 蓝牙 LE → LIGHTSPEED → USB 循环，保持手动选择 |
| 拔线 | 从 USB 回到上一次选中的无线模式。已在无线模式时继续使用该模式。冷启动默认 LIGHTSPEED |

[按键模块](firmware/mouse_mode.c) 使用 15 ms 消抖。长按按住期间没有动作，松开确认后只触发一次。如果按住按键期间自动切换了连接，需松开后重新按下才能手动切换。

板级固件应定时采样物理 DPI 键，例如每 5 ms 调用一次 `mouse_mode_update`。函数输出目标模式，由板级驱动接管鼠标报告的传输。传入的 `usb_available` 表示已建立且仍接着的 USB 数据会话，单独的充电电源不触发有线优先。选择无线时应继续检测这次插线，随后一次拔插才重新触发 USB 优先。

## 实机适配进度

罗技为 G304 X 列出的连接方式是 USB-C 有线和 LIGHTSPEED。实机的 HID++ 更新控制功能可供识别，但目前没有找到此型号用于装载自定义应用的公开接口或可恢复的板级固件工程。要让按键模块在原板生效，需要在板级工程中接入 DPI 按键、HERO 传感器、USB、BLE HID 和兼容原装接收器的 LIGHTSPEED 实现。Nordic 已提供 BLE HID 鼠标示例，原板和原装接收器的适配仍需对应资料。[罗技连接说明](https://support.logi.com/hc/en-001/articles/36566654201239-How-to-connect-the-G304-X-G305-X-gaming-mouse-to-a-computer) · [Nordic BLE HID 鼠标示例](https://github.com/nrfconnect/sdk-nrf/tree/main/samples/bluetooth/peripheral_hids_mouse)

### USB 更新与板级调试

实机的 HID++ 设备信息返回了应用 PID `C0A7` 和引导程序 PID `ABE5`。运行态只列出更新控制功能 `0x00C3` v2，未列出旧版未签名更新控制 `0x00C1`。罗技的发布说明确认 G HUB 可更新到同型号原厂固件 40.1.8。此路径能否接收自定义应用仍无实机证据，原厂固件也尚未读回。[HID++ 功能定义](https://github.com/pwr-Solaar/Solaar/blob/master/lib/logitech_receiver/hidpp20_constants.py) · [罗技固件更新说明](https://support.logi.com/hc/zh-cn/articles/40270450396183-Logitech-G-HUB)

罗技的天线报告确认 MR0142 和 G304 X 的 MR0126 共用硬件，陶瓷天线覆盖 2.4–2.4835 GHz。报告没有给出主板 SWD 焊盘定义。通过 SWD 走原板编程还需要调试器和实际焊盘识别，才能检查调试访问状态和原厂固件能否备份。[罗技天线报告，第 2–3 页](https://device.report/m/e7ac3582e80888e423a6976ba3d76893fdee8ce10f259776ae033d7ae3bb327a.pdf#page=2) · [Nordic 外部板调试说明](https://docs.nordicsemi.com/r/bundle/ug_nrf52833_dk/page/ug/dk/ext_programming_support_p19.html)

### nRF52833 DK 蓝牙 HID 固件

[开发板工程](firmware/nrf52833-dk/Cargo.toml) 使用 Nordic S140 v7.2.0 运行加密的蓝牙 HID 服务。板上四键分别生成左键、向右移动、向左移动和向上滚动。开发板用固定电量值，配对信息在 RAM 中保留到掉电。固件用 HID 报告协议描述五个按键、16 位 X/Y 位移和滚轮，也包含 Boot Mouse 报告。

~~~sh
rustup target add thumbv7em-none-eabihf
make firmware-dk
~~~

应用 ELF 位于 `build/nrf52833-dk/thumbv7em-none-eabihf/release/mouse-hid-dk`。已验证应用从 `0x27000` 起装载，并与 Nordic 原版 S140 v7.2.0 的 Flash 区间无重叠。此镜像使用 Nordic 开发板的引脚和内存布局。开发板的实际蓝牙配对，以及 G304 X 原板的 HERO、DPI 按键和原装接收器接入，均待硬件联调。[Nordic S140 下载](https://www.nordicsemi.com/Products/Development-software/S140/Download)

## 复查

在项目目录执行以下命令可以复查实机参数。工具通过厂商接口发送信息查询，macOS 上以共享方式打开设备。

~~~sh
uv run --script tools/inspect_mouse.py
uv run --script tools/inspect_mouse.py --receiver
uv run --script tools/inspect_mouse.py --backup-profiles
~~~

`--receiver` 读取这只 C547 接收器的配对信息，并向配对的 G304 X 查询 HID++ 协议版本。`wireless_hidpp` 有版本号时，表示查询当时无线链路可用。值为 `null` 时，可查看 `paired_wireless_model_id` 确认配对记录。

`--backup-profiles` 在有线检测结果中附带 HID++ `0x8100` 可读取的板载配置扇区、当前配置槽和内置出厂配置数据。JSON 保存扇区原始内容，并记录已写入的板载扇区的 CRC 校验结果。配置快照不包含应用固件、引导程序和整片 Flash。实机备份存放在本地 `backups/`。[板载配置的扇区格式](https://github.com/OpenMouse-Project/mouse-protocol/blob/main/docs/logitech-onboard-profiles.md)

`make check` 运行按键行为和协议字段解码测试，并将按键模块交叉编译为 Cortex-M4 可重定位目标文件。鼠标目前仍运行上述原厂固件。
