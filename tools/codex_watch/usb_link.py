"""Discover StackChan on the ESP32-S3 native serial port."""
import re
import serial
from serial.tools import list_ports


class UsbLink:
    def __init__(self, serial_number=None):
        self.serial_number = serial_number
        self.port = None
        self.sent_open = False
        self.pending = b""

    def connect(self):
        candidates = [p for p in list_ports.comports()
                      if (p.vid, p.pid) == (0x303A, 0x1001)
                      and (not self.serial_number or p.serial_number == self.serial_number)]
        if len(candidates) != 1:
            return
        port = serial.Serial(baudrate=115200, timeout=0, write_timeout=0.5, exclusive=True)
        port.dtr = port.rts = False
        port.port = candidates[0].device
        port.open()
        self.port = port
        self.sent_open = False
        self.pending = b""

    def update(self, monitor, rows, now):
        try:
            if self.port is None:
                self.connect()
            if self.port is None:
                return
            data = self.pending + self.port.read(4096)
            lines = data.split(b"\n")
            self.pending = lines.pop()[-80:]
            for line in reversed(lines):
                match = re.fullmatch(rb"STACKY/1 (OPEN|[0-9]{6})", line.strip())
                if not match:
                    continue
                token = match[1]
                if token == b"OPEN":
                    if not self.sent_open:
                        self.port.write(b"CODEX/1 OPEN\n")
                else:
                    self.sent_open = True
                    packet = monitor.packet(rows, token.decode(), now)
                    self.port.write(b"CODEX/1 " + packet + b"\n")
                break
        except OSError:
            if self.port is not None:
                self.port.close()
            self.port = None
