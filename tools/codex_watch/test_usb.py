import json
import os
import pty
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from watch import Monitor
try:
    from usb_link import UsbLink
except ModuleNotFoundError as error:
    if error.name != "serial":
        raise
    UsbLink = None


@unittest.skipIf(UsbLink is None, "install pyserial for serial integration tests")
class UsbTest(unittest.TestCase):
    def test_handshake_and_reconnect(self):
        link = UsbLink()
        monitor = Monitor()
        def update():
            link.update(monitor, [("Only this title", "Working")], 1)
        for _ in range(2):
            master, slave = pty.openpty()
            device = SimpleNamespace(vid=0x303A, pid=0x1001, device=os.ttyname(slave))
            with patch("usb_link.list_ports.comports", return_value=[device]):
                update()
                os.set_blocking(master, False)
                os.write(master, b"boot log\nSTACKY/1 OP")
                update()
                self.assertRaises(BlockingIOError, os.read, master, 100)
                os.write(master, b"EN\n")
                update()
                self.assertEqual(os.read(master, 100), b"CODEX/1 OPEN\n")
                os.write(master, b"STACKY/1 012345\n")
                update()
                packet = os.read(master, 1024)
                self.assertTrue(packet.startswith(b"CODEX/1 "))
                self.assertEqual(json.loads(packet[8:])["code"], "012345")
                os.write(master, b"STACKY/1 OPEN\n")
                update()
                self.assertRaises(BlockingIOError, os.read, master, 100)
                os.close(master)
                os.close(slave)
                update()
                self.assertIsNone(link.port)
