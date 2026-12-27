"""Backup and installation for a K151 with a 16 MiB ESP32-S3 CoreS3."""

import argparse
import datetime
import hashlib
import json
import os
from pathlib import Path
import esptool
from serial.tools import list_ports

ROOT = Path(__file__).resolve().parent
SIZE = 16 * 1024 * 1024
BACKUPS = Path.home() / "Library/Application Support/StackyFlasher/Backups"


def check(ok, reason):
    if not ok:
        raise SystemExit(reason)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def images():
    manifest = json.loads((ROOT / "images.json").read_text())
    parts = []
    limits = {0: 0x8000, 0x8000: 0x1000, 0xD000: 0x2000, 0x20000: 0x4F0000, 0xA00000: 0x400000}
    for item in manifest["images"]:
        data = (ROOT / item["file"]).read_bytes()
        offset = item["offset"]
        check(offset in limits and 0 < len(data) <= limits.pop(offset), "Incorrect image layout")
        check(sha(data) == item["sha256"], "Incorrect checksum for " + item["file"])
        parts.append((offset, data))
    check(not limits and manifest["settings"]["flash_size"] == "16MB", "Wrong flash layout")
    return sorted(parts), manifest["settings"]


def backup(chip, uid):
    folder = BACKUPS / (datetime.datetime.now().strftime("%Y%m%d-%H%M%S-") + uid)
    folder.mkdir(mode=0o700, parents=True, exist_ok=False)
    print("Reading all 16 MiB before writing. Leave USB plugged in.")
    data = esptool.read_flash(chip, 0, SIZE)
    check(
        len(data) == SIZE and len(set(data[:65536])) > 1, "Flash read incomplete or blank. Stopped."
    )
    path = folder / "backup.bin"
    with path.open("xb") as out:
        out.write(data)
        out.flush()
        os.fsync(out.fileno())
    check(path.read_bytes() == data, "Backup read-back failed")
    esptool.verify_flash(chip, [(0, data)])
    (folder / "backup.json").write_text(json.dumps({"device": uid, "sha256": sha(data)}))
    print("Verified backup (keep private):", path)
    return data


def install(chip, restore, backup_only):
    check(chip.CHIP_NAME == "ESP32-S3", "This firmware requires an ESP32-S3.")
    check(
        not chip.secure_download_mode
        and not chip.get_secure_boot_enabled()
        and not chip.get_flash_encryption_enabled(),
        "Protected device. No writes.",
    )
    uid = bytes(chip.read_mac()).hex()
    chip = esptool.run_stub(chip)
    esptool.attach_flash(chip)
    check(esptool.detect_flash_size(chip) == "16MB", "Expected a 16 MB flash. No writes.")
    if restore:
        info = json.loads(restore.with_suffix(".json").read_text())
        raw = restore.read_bytes()
        check(
            len(raw) == SIZE and sha(raw) == info["sha256"] and info["device"] == uid,
            "This backup is invalid or belongs to another unit.",
        )
        parts, settings = [(0, raw)], {}
    else:
        parts, settings = images()
    backup(chip, uid)
    if backup_only:
        esptool.reset_chip(chip)
        return
    action = "RESTORE" if restore else "FLASH"
    print(
        "Restore will replace the entire flash."
        if restore
        else "This installs unofficial K151 firmware, bootloader, partition table, OTA data and assets."
    )
    answer = input("Confirm this is your M5Stack StackChan K151. Type " + action + " to continue: ")
    if answer.strip() != action:
        print("Cancelled. No flash writes.")
        esptool.reset_chip(chip)
        return
    esptool.write_flash(chip, parts, **settings)
    esptool.verify_flash(chip, parts, **settings)
    esptool.reset_chip(chip)
    print("Flash verified. The device is restarting.")
    if not restore:
        print("For USB sessions, start the Mac helper next. Run this in the same folder.")
        print("python3 tools/codex_watch/install_mac.py")


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--restore", type=Path)
    group.add_argument("--backup-only", action="store_true")
    args = parser.parse_args()
    candidates = [p.device for p in list_ports.comports() if (p.vid, p.pid) == (0x303A, 0x1001)]
    check(
        len(candidates) == 1,
        "Connect one K151 via native USB with a data cable. Close other serial monitors.",
    )
    print("Connecting to", candidates[0])
    with esptool.detect_chip(candidates[0]) as chip:
        install(chip, args.restore, args.backup_only)


if __name__ == "__main__":
    main()
