use core::cell::{Cell, RefCell};
use nrf_softdevice::ble::gatt_server;
use nrf_softdevice::ble::security::SecurityHandler;
use nrf_softdevice::ble::{Connection, EncryptionInfo, IdentityKey, MasterId};

#[derive(Clone, Copy)]
struct Peer {
    id: IdentityKey,
    master: MasterId,
    key: EncryptionInfo,
}

pub struct Bond {
    peer: Cell<Option<Peer>>,
    attributes: RefCell<[u8; 64]>,
    attributes_len: Cell<usize>,
}

impl Bond {
    pub const fn new() -> Self {
        Self {
            peer: Cell::new(None),
            attributes: RefCell::new([0; 64]),
            attributes_len: Cell::new(0),
        }
    }

    fn matches(&self, conn: &Connection) -> bool {
        self.peer
            .get()
            .is_some_and(|peer| peer.id.is_match(conn.peer_address()))
    }
}

impl SecurityHandler for Bond {
    fn can_bond(&self, conn: &Connection) -> bool {
        self.peer.get().is_none() || self.matches(conn)
    }

    fn on_bonded(&self, _: &Connection, master: MasterId, key: EncryptionInfo, id: IdentityKey) {
        self.peer.set(Some(Peer { id, master, key }));
        self.attributes_len.set(0);
    }

    fn get_key(&self, _: &Connection, master: MasterId) -> Option<EncryptionInfo> {
        self.peer
            .get()
            .filter(|peer| peer.master == master)
            .map(|peer| peer.key)
    }

    fn save_sys_attrs(&self, conn: &Connection) {
        if self.matches(conn) {
            let length = gatt_server::get_sys_attrs(conn, &mut *self.attributes.borrow_mut());
            self.attributes_len.set(length.unwrap_or(0));
        }
    }

    fn load_sys_attrs(&self, conn: &Connection) {
        let length = self.attributes_len.get();
        let bytes = self.attributes.borrow();
        let saved = (self.matches(conn) && length > 0).then_some(&bytes[..length]);
        if gatt_server::set_sys_attrs(conn, saved).is_err() && saved.is_some() {
            let _ = gatt_server::set_sys_attrs(conn, None);
        }
    }
}
