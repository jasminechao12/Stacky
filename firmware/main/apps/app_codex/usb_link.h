#pragma once
#include <cstdint>

namespace codex {
// The launcher advertises OPEN. Only the foreground monitor requests session data.
const char* receive_usb(uint32_t now, const char* token);
void stop_usb();
}
