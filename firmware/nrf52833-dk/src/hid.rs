use core::{cell::Cell, ptr, slice};
use nrf_softdevice::ble::gatt_server::builder::ServiceBuilder;
use nrf_softdevice::ble::gatt_server::characteristic::{Attribute, Metadata, Properties};
use nrf_softdevice::ble::gatt_server::{self, RegisterError, WriteOp};
use nrf_softdevice::ble::{Connection, SecurityMode, Uuid};
use nrf_softdevice::Softdevice;

const REPORT_LEN: usize = 6;
const BOOT_LEN: usize = 3;
const ENCRYPTED: SecurityMode = SecurityMode::JustWorks;

extern "C" {
    static mouse_hid_report_map: u8;
    static mouse_hid_report_map_size: usize;
    fn mouse_hid_encode(report: *mut u8, buttons: u8, x: i16, y: i16, wheel: i8);
    fn mouse_hid_encode_boot(report: *mut u8, buttons: u8, x: i16, y: i16);
}

fn report_map() -> &'static [u8] {
    // Both symbols describe the same immutable array in mouse_hid_report.c.
    unsafe {
        slice::from_raw_parts(
            ptr::addr_of!(mouse_hid_report_map),
            mouse_hid_report_map_size,
        )
    }
}

pub struct Hid {
    report: u16,
    boot_report: u16,
    protocol_mode: u16,
    control_point: u16,
    boot: Cell<bool>,
    suspended: Cell<bool>,
}

impl Hid {
    pub fn new(sd: &mut Softdevice) -> Result<Self, RegisterError> {
        let mut hid = ServiceBuilder::new(sd, Uuid::new_16(0x1812))?;
        let read = Metadata::new(Properties::new().read());
        let notify = Metadata::with_security(Properties::new().read().notify(), ENCRYPTED);
        let command = Metadata::new(Properties::new().write_without_response());

        hid.add_characteristic(
            Uuid::new_16(0x2a4a),
            Attribute::new([0x11, 0x01, 0, 0x02]).security(ENCRYPTED),
            read.clone(),
        )?;
        hid.add_characteristic(
            Uuid::new_16(0x2a4b),
            Attribute::new(report_map()).security(ENCRYPTED),
            read,
        )?;

        let mut input = hid.add_characteristic(
            Uuid::new_16(0x2a4d),
            Attribute::new([0; REPORT_LEN]).security(ENCRYPTED),
            notify.clone(),
        )?;
        input.add_descriptor(
            Uuid::new_16(0x2908),
            Attribute::new([0, 1]).security(ENCRYPTED),
        )?;
        let report = input.build().value_handle;
        let boot_report = hid
            .add_characteristic(
                Uuid::new_16(0x2a33),
                Attribute::new([0; BOOT_LEN]).security(ENCRYPTED),
                notify,
            )?
            .build()
            .value_handle;
        let protocol_mode = hid
            .add_characteristic(
                Uuid::new_16(0x2a4e),
                Attribute::new([1]).security(ENCRYPTED),
                Metadata::new(Properties::new().read().write_without_response()),
            )?
            .build()
            .value_handle;
        let control_point = hid
            .add_characteristic(
                Uuid::new_16(0x2a4c),
                Attribute::new([0]).security(ENCRYPTED),
                command,
            )?
            .build()
            .value_handle;
        hid.build();

        // This USB-powered development kit provides a fixed battery value.
        let mut battery = ServiceBuilder::new(sd, Uuid::new_16(0x180f))?;
        battery.add_characteristic(
            Uuid::new_16(0x2a19),
            Attribute::new([100]),
            Metadata::new(Properties::new().read().notify()),
        )?;
        battery.build();
        let mut info = ServiceBuilder::new(sd, Uuid::new_16(0x180a))?;
        info.add_characteristic(
            Uuid::new_16(0x2a50),
            Attribute::new([1, 0x59, 0, 0, 0, 0, 1]),
            Metadata::new(Properties::new().read()),
        )?;
        info.build();

        Ok(Self {
            report,
            boot_report,
            protocol_mode,
            control_point,
            boot: Cell::new(false),
            suspended: Cell::new(false),
        })
    }

    pub fn reset(&self, sd: &Softdevice) {
        self.boot.set(false);
        self.suspended.set(false);
        gatt_server::set_value(sd, self.protocol_mode, &[1]).expect("reset protocol mode");
        gatt_server::set_value(sd, self.report, &[0; REPORT_LEN]).expect("reset mouse report");
        gatt_server::set_value(sd, self.boot_report, &[0; BOOT_LEN]).expect("reset boot report");
    }

    pub fn notify(&self, conn: &Connection, buttons: u8, x: i16, y: i16, wheel: i8) -> bool {
        if self.suspended.get()
            || !matches!(
                conn.security_mode(),
                SecurityMode::JustWorks | SecurityMode::Mitm | SecurityMode::LescMitm
            )
        {
            return false;
        }

        if self.boot.get() {
            let mut report = [0; BOOT_LEN];
            // The C encoder writes exactly BOOT_LEN bytes into this array.
            unsafe { mouse_hid_encode_boot(report.as_mut_ptr(), buttons, x, y) };
            gatt_server::notify_value(conn, self.boot_report, &report).is_ok()
        } else {
            let mut report = [0; REPORT_LEN];
            // The C encoder writes exactly REPORT_LEN bytes into this array.
            unsafe { mouse_hid_encode(report.as_mut_ptr(), buttons, x, y, wheel) };
            gatt_server::notify_value(conn, self.report, &report).is_ok()
        }
    }
}

impl gatt_server::Server for Hid {
    type Event = ();

    fn on_write(
        &self,
        _: &Connection,
        handle: u16,
        _: WriteOp,
        offset: usize,
        data: &[u8],
    ) -> Option<()> {
        if offset == 0 {
            match data {
                [mode @ (0 | 1)] if handle == self.protocol_mode => self.boot.set(*mode == 0),
                [command @ (0 | 1)] if handle == self.control_point => {
                    self.suspended.set(*command == 0)
                }
                _ => {}
            }
        }
        None
    }
}
