#![no_std]
#![no_main]

mod bond;
mod hid;

use bond::Bond;
use core::mem;
use embassy_executor::Spawner;
use embassy_futures::select::select;
use embassy_nrf::gpio::{AnyPin, Input, Pin, Pull};
use embassy_time::{Duration, Ticker, Timer};
use hid::Hid;
use nrf_softdevice::ble::advertisement_builder::{
    LegacyAdvertisementBuilder, LegacyAdvertisementPayload,
};
use nrf_softdevice::ble::{gatt_server, peripheral, Connection};
use nrf_softdevice::{raw, Softdevice};
use panic_halt as _;
use static_cell::StaticCell;

const DEVICE_NAME: &str = "Mouse HID DK";
const ADVERTISEMENT: &[u8] = &[
    2, 0x01, 0x06, // General discoverability, LE only.
    3, 0x03, 0x12, 0x18, // HID service.
    3, 0x19, 0xc2, 0x03, // Mouse appearance.
];
const SCAN_RESPONSE: LegacyAdvertisementPayload = LegacyAdvertisementBuilder::new()
    .full_name(DEVICE_NAME)
    .build();

#[embassy_executor::task]
async fn softdevice_task(sd: &'static Softdevice) -> ! {
    sd.run().await
}

struct Buttons<'a> {
    left: Input<'a, AnyPin>,
    move_right: Input<'a, AnyPin>,
    move_left: Input<'a, AnyPin>,
    scroll: Input<'a, AnyPin>,
}

async fn send_test_input(conn: &Connection, hid: &Hid, buttons: &Buttons<'_>) {
    let mut ticker = Ticker::every(Duration::from_millis(20));
    let mut last_buttons = None;
    loop {
        let left = u8::from(buttons.left.is_low());
        let x =
            8 * (i16::from(buttons.move_right.is_low()) - i16::from(buttons.move_left.is_low()));
        let wheel = i8::from(buttons.scroll.is_low());
        if (last_buttons != Some(left) || x != 0 || wheel != 0)
            && hid.notify(conn, left, x, 0, wheel)
        {
            last_buttons = Some(left);
        }
        ticker.next().await;
    }
}

#[embassy_executor::main]
async fn main(spawner: Spawner) {
    let board = embassy_nrf::init(Default::default());
    let buttons = Buttons {
        left: Input::new(board.P0_11.degrade(), Pull::Up),
        move_right: Input::new(board.P0_12.degrade(), Pull::Up),
        move_left: Input::new(board.P0_24.degrade(), Pull::Up),
        scroll: Input::new(board.P0_25.degrade(), Pull::Up),
    };

    let sd = Softdevice::enable(&nrf_softdevice::Config {
        clock: Some(raw::nrf_clock_lf_cfg_t {
            source: raw::NRF_CLOCK_LF_SRC_XTAL as u8,
            rc_ctiv: 0,
            rc_temp_ctiv: 0,
            accuracy: raw::NRF_CLOCK_LF_ACCURACY_50_PPM as u8,
        }),
        conn_gap: Some(raw::ble_gap_conn_cfg_t {
            conn_count: 1,
            event_length: 6,
        }),
        gatts_attr_tab_size: Some(raw::ble_gatts_cfg_attr_tab_size_t {
            attr_tab_size: 3072,
        }),
        gap_device_name: Some(raw::ble_gap_cfg_device_name_t {
            p_value: DEVICE_NAME.as_ptr() as *mut u8,
            current_len: DEVICE_NAME.len() as u16,
            max_len: DEVICE_NAME.len() as u16,
            write_perm: unsafe { mem::zeroed() },
            _bitfield_1: raw::ble_gap_cfg_device_name_t::new_bitfield_1(
                raw::BLE_GATTS_VLOC_STACK as u8,
            ),
        }),
        ..Default::default()
    });
    let hid = Hid::new(sd).expect("register Bluetooth mouse");
    spawner
        .spawn(softdevice_task(sd))
        .expect("spawn SoftDevice task");

    static BOND: StaticCell<Bond> = StaticCell::new();
    let bond = BOND.init(Bond::new());
    let config = peripheral::Config::default();
    loop {
        hid.reset(sd);
        let adv = peripheral::ConnectableAdvertisement::ScannableUndirected {
            adv_data: ADVERTISEMENT,
            scan_data: &SCAN_RESPONSE,
        };
        match peripheral::advertise_pairable(sd, adv, &config, bond).await {
            Ok(conn) => {
                select(
                    gatt_server::run(&conn, &hid, |_| {}),
                    send_test_input(&conn, &hid, &buttons),
                )
                .await;
            }
            Err(_) => Timer::after_millis(250).await,
        }
    }
}
