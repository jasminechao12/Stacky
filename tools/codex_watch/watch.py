"""Read-only Codex turn monitor. USB requires pyserial."""
import argparse
import json
import os
from pathlib import Path
import socket
import sqlite3
import subprocess
import sys
import time

STATES = {"task_started": "Working", "turn_started": "Working",
          "task_complete": "Done", "turn_complete": "Done",
          "turn_aborted": "Stopped", "turn_failed": "Failed"}
DEVICE_LIMIT = 30


def sessions(home, pins, limit):
    files = [p for p in home.glob("state_*.sqlite") if p.stem[6:].isdigit()]
    if not files:
        raise FileNotFoundError(f"No Codex state database in {home}")
    db = max(files, key=lambda p: int(p.stem[6:]))
    conn = sqlite3.connect(db.as_uri() + "?mode=ro", uri=True, timeout=1)
    try:
        sql = """SELECT id, title, rollout_path FROM threads
                 WHERE archived=0 AND lower(source) NOT LIKE '%subagent%'"""
        if pins:
            sql += " AND id IN (" + ",".join("?" for _ in pins) + ")"
        columns = {r[1] for r in conn.execute("PRAGMA table_info(threads)")}
        recent = "COALESCE(updated_at_ms, updated_at*1000)" if "updated_at_ms" in columns else "updated_at"
        rows = conn.execute(sql + f" ORDER BY {recent} DESC, id LIMIT ?",
                            [*pins, len(pins) or limit]).fetchall()
    finally:
        conn.close()

    # Codex stores explicit renames in an append-only index, newest entry wins.
    names = {}
    try:
        with (home / "session_index.jsonl").open("rb") as index:
            for line in index:
                try:
                    entry = json.loads(line)
                    if isinstance(entry["thread_name"], str):
                        names[entry["id"]] = entry["thread_name"]
                except (KeyError, ValueError, TypeError):
                    continue
    except FileNotFoundError:
        pass
    return [(key, names.get(key) or title, path) for key, title, path in rows]


class Tail:
    def __init__(self):
        self.identity = None
        self.offset = 0
        self.state = "Unknown"
        self.turn = None
        self.pending = set()

    def read(self, path):
        finished = False
        with open(path, "rb") as stream:
            stat = os.fstat(stream.fileno())
            identity = (path, stat.st_ino)
            initial = identity != self.identity or stat.st_size < self.offset
            if initial:
                self.identity = identity
                self.turn = None
                self.state = "Unknown"
                self.pending.clear()
                self.offset = max(0, stat.st_size - 2**20)
            stream.seek(self.offset)
            for line in stream:
                if not line.endswith(b"\n"):
                    break
                self.offset += len(line)
                if b'event_msg' not in line and b'function_call' not in line:
                    continue
                try:
                    entry = json.loads(line)
                except (ValueError, UnicodeError):
                    continue
                if not isinstance(entry, dict):
                    continue
                payload = entry.get("payload")
                if not isinstance(payload, dict):
                    continue
                if entry.get("type") == "response_item":
                    call = payload.get("call_id")
                    if not isinstance(call, str) or not call:
                        continue
                    if payload.get("type") == "function_call_output":
                        self.pending.discard(call)
                    elif (payload.get("type") == "function_call" and
                          payload.get("name") in ("request_user_input", "request_permissions")):
                        self.pending.add(call)
                    continue
                if entry.get("type") != "event_msg":
                    continue
                status = STATES.get(payload.get("type"))
                if not status:
                    continue
                turn = payload.get("turn_id")
                if status != "Working" and self.turn and turn and turn != self.turn:
                    continue
                self.pending.clear()
                if status == "Working":
                    self.turn = turn
                if status == "Done" and self.state != "Done" and not initial:
                    finished = True
                self.state = status
            # A silent log cannot prove a process is still alive.
            status = self.state
            if self.pending:
                status = "Needs you"
            if status == "Working" and time.time() - stat.st_mtime > 900:
                status = "Quiet"
            return status, finished


class Monitor:
    def __init__(self, home=None):
        self.requests = home / "stacky-requests" if home else None
        self.waiting = set()
        self.ask_sequence = 0
        self.tails = {}
        self.alert = ""
        self.until = 0
        self.sequence = 0

    def scan(self, threads, now):
        rows, done, tails, waiting = [], [], {}, set()
        for key, title, path in threads:
            title = " ".join(title.split())
            title = "".join(c for c in title if c.isprintable()) or key[:8]
            tail = tails[key] = self.tails.get(key) or Tail()
            try:
                status, finished = tail.read(path)
            except OSError:
                status, finished = "Unknown", False
            if (self.requests and status in ("Working", "Quiet") and tail.turn
                    and key and Path(key).name == key):
                try:
                    if (self.requests / key).read_text() == tail.turn:
                        status = "Needs you"
                except (OSError, UnicodeError):
                    pass
            if status == "Needs you":
                waiting.add((key, tail.turn))
            if finished:
                done.append(title)
            rows.append((title, status))
        if waiting - self.waiting:
            self.ask_sequence = max(self.ask_sequence + 1, time.time_ns() // 1000000)
        self.waiting = waiting
        self.tails = tails
        if done:
            self.sequence = max(self.sequence + 1, time.time_ns() // 1000000)
            self.alert = done[0][:32] + (f" +{len(done)-1}" if len(done)>1 else "")
            self.until = now + 8
        return rows

    def packet(self, rows, code, now):
        return json.dumps(dict(code=code, seq=self.sequence, ask_seq=self.ask_sequence,
                               working=sum(s == "Working" for _, s in rows), total=len(rows),
                               done=self.alert if now < self.until else "",
                               rows=[[n[:36], s] for n, s in rows]),
                          ensure_ascii=False, separators=(",", ":")).encode()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--home", type=Path, default=Path(os.getenv("CODEX_HOME", "~/.codex")))
    parser.add_argument("--limit", type=int, default=15)
    parser.add_argument("--pin", action="append", default=[], help="Exact thread ID, repeatable")
    parser.add_argument("--list", action="store_true", help="Print thread IDs and exit")
    parser.add_argument("--notify", action="store_true", help="Show macOS completion notifications")
    parser.add_argument("--usb", action="store_true", help="Automatically connect via USB")
    parser.add_argument("--serial-number", help="Restrict USB to one ESP32 serial number")
    parser.add_argument("--robot", help="StackChan IPv4 address")
    parser.add_argument("--code", help="Six digits shown on the device")
    args = parser.parse_args()
    if not 1 <= args.limit <= 500 or len(args.pin)>500:
        parser.error("Choose 1 to 500 sessions")
    if args.notify and sys.platform != "darwin":
        parser.error("--notify needs macOS")
    if args.robot and not (args.code and len(args.code)==6 and args.code.isdigit()):
        parser.error("--robot requires --code")
    if (args.robot or args.usb) and (len(args.pin) or args.limit) > DEVICE_LIMIT:
        parser.error("The device supports up to 30 sessions")
    usb = None
    if args.usb:
        from usb_link import UsbLink
        usb = UsbLink(args.serial_number)
    home = args.home.expanduser().resolve()
    monitor = Monitor(home)
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        while True:
            try:
                threads = sessions(home, args.pin, args.limit)
                now = time.monotonic()
                previous = monitor.sequence
                rows = monitor.scan(threads, now)
                if args.notify and previous != monitor.sequence:
                    script = ('on run argv\n'
                              'display notification (item 1 of argv) with title "Codex turn finished"\n'
                              'end run')
                    subprocess.run(["/usr/bin/osascript", "-e", script, "--", monitor.alert],
                                   check=False)
                if args.list:
                    for (key, _, _), (name, state) in zip(threads, rows):
                        print(key, state, name)
                    return
                if usb:
                    usb.update(monitor, rows, now)
                if args.robot:
                    sock.sendto(monitor.packet(rows, args.code, now), (args.robot, 47815))
                if sys.stdout.isatty():
                    print("\033[2J\033[H", end="")
                print(time.strftime("%H:%M:%S"), " Local Codex sessions", len(rows))
                for name, state in rows:
                    print(f"{state:8} {name}")
                if now < monitor.until:
                    print("Finished:", monitor.alert)
            except (sqlite3.Error, OSError) as error:
                if args.list:
                    raise SystemExit(str(error))
                print(error, file=sys.stderr)
            time.sleep(0.5 if usb else 2)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
