CLANG ?= clang
PYTHON ?= python3
WARNINGS = -std=c11 -Wall -Wextra -Wpedantic -Werror

.PHONY: check firmware-dk
check: build/mouse_mode_test build/mouse_mode.cortex-m4.o build/mouse_hid_report_test
	./build/mouse_mode_test
	./build/mouse_hid_report_test
	$(PYTHON) -B -m unittest discover -s tests -p 'test_*.py'

build:
	mkdir -p $@

build/mouse_mode_test: firmware/mouse_mode.c firmware/mouse_mode.h tests/mouse_mode_test.c | build
	$(CC) $(WARNINGS) -Ifirmware firmware/mouse_mode.c tests/mouse_mode_test.c -o $@

build/mouse_mode.cortex-m4.o: firmware/mouse_mode.c firmware/mouse_mode.h | build
	$(CLANG) --target=arm-none-eabi -mcpu=cortex-m4 -mthumb -ffreestanding -Os $(WARNINGS) -c $< -o $@

build/mouse_hid_report_test: firmware/mouse_hid_report.c firmware/mouse_hid_report.h tests/mouse_hid_report_test.c | build
	$(CC) $(WARNINGS) -Ifirmware firmware/mouse_hid_report.c tests/mouse_hid_report_test.c -o $@

firmware-dk:
	cargo build --locked --release --target thumbv7em-none-eabihf --target-dir build/nrf52833-dk --manifest-path firmware/nrf52833-dk/Cargo.toml
