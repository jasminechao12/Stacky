#include "usb_link.h"
#include <driver/usb_serial_jtag.h>
#include <cstdio>
#include <cstring>

namespace codex {
namespace {
bool owned;
uint32_t advertised;
char line[6144];
size_t used;
}

void stop_usb()
{
    if (owned) usb_serial_jtag_driver_uninstall();
    owned = false;
    used = 0;
}

const char* receive_usb(uint32_t now, const char* token)
{
    if (!usb_serial_jtag_is_connected()) {
        used = 0;
        return nullptr;
    }
    if (!owned) {
        if (usb_serial_jtag_is_driver_installed()) return nullptr;
        usb_serial_jtag_driver_config_t cfg = USB_SERIAL_JTAG_DRIVER_CONFIG_DEFAULT();
        cfg.rx_buffer_size = 8192;
        if (usb_serial_jtag_driver_install(&cfg) != ESP_OK) return nullptr;
        owned = true;
        advertised = now - 500;
    }
    if (now - advertised >= 500) {
        char msg[32];
        int len = snprintf(msg, sizeof(msg), "\nSTACKY/1 %s\n", token);
        usb_serial_jtag_write_bytes(msg, len, 0);
        advertised = now;
    }
    char chunk[512];
    int n = usb_serial_jtag_read_bytes(chunk, sizeof(chunk), 0);
    for (int i = 0; i < n; ++i) {
        if (chunk[i] == '\n') {
            line[used] = 0;
            used = 0;
            if (strncmp(line, "CODEX/1 ", 8) == 0) return line + 8;
        } else if (used + 1 < sizeof(line)) {
            line[used++] = chunk[i];
        }
    }
    return nullptr;
}
}
