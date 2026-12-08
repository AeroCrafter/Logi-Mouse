use std::{env, fs, path::PathBuf};

fn main() {
    println!("cargo:rerun-if-changed=memory.x");
    println!("cargo:rerun-if-changed=../mouse_hid_report.c");
    println!("cargo:rerun-if-changed=../mouse_hid_report.h");

    let output = PathBuf::from(env::var_os("OUT_DIR").expect("Cargo output directory"));
    fs::copy("memory.x", output.join("memory.x")).expect("copy memory layout");
    println!("cargo:rustc-link-search={}", output.display());
    // Keep ELF headers out of loadable segments below the application flash window.
    println!("cargo:rustc-link-arg=--nmagic");
    println!("cargo:rustc-link-arg=-Tlink.x");

    let objects = cc::Build::new()
        .compiler(env::var("CC").unwrap_or_else(|_| String::from("clang")))
        .file("../mouse_hid_report.c")
        .flag("-ffreestanding")
        .compile_intermediates();
    for object in objects {
        println!("cargo:rustc-link-arg={}", object.display());
    }
}
