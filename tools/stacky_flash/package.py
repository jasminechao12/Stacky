"""Package a K151 build for macOS from an activated ESP-IDF 6.1 shell."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZIP_DEFLATED

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
FIRMWARE = REPO / "firmware"
LIMITS = {0: 0x8000, 0x8000: 0x1000, 0xD000: 0x2000, 0x20000: 0x4F0000, 0xA00000: 0x400000}


def check(ok, reason):
    if not ok:
        raise SystemExit(reason)


def package(build):
    target = build / "Stacky-K151.zip"
    manifest = json.loads((build / "flasher_args.json").read_text())
    check(manifest["extra_esptool_args"]["chip"] == "esp32s3", "Incorrect chip")
    check(manifest["flash_settings"]["flash_size"] == "16MB", "Incorrect flash size")
    parts = {int(a, 0): build / name for a, name in manifest["flash_files"].items()}
    check(parts.keys() == LIMITS.keys(), "Unexpected regions in flash manifest")
    files = {
        name: (HERE / name).read_bytes() for name in ("START-HERE.txt", "flash.py", "flash-mac.sh")
    }
    for name in ("README.md", "watch.py", "usb_link.py", "approval_hook.py", "install_mac.py"):
        path = Path("tools/codex_watch") / name
        files[path.as_posix()] = (REPO / path).read_bytes()
    files["FIRMWARE-LICENSE.txt"] = (FIRMWARE / "LICENSE").read_bytes()
    generator = Path(os.environ["IDF_PATH"]) / "components/partition_table/gen_esp32part.py"
    with TemporaryDirectory() as folder:
        expected = Path(folder) / "expected.bin"
        subprocess.run(
            [sys.executable, generator, FIRMWARE / "partitions.csv", expected], check=True
        )
        table = expected.read_bytes()
    images = []
    for address, path in sorted(parts.items()):
        check(path.resolve().is_relative_to(build.resolve()), "Unexpected flash path")
        content = path.read_bytes()
        check(0 < len(content) <= LIMITS[address], "Wrong size for " + path.name)
        if address in (0, 0x20000):
            subprocess.run(
                [sys.executable, "-m", "esptool", "--chip", "esp32s3", "image-info", path],
                check=True,
            )
        if address == 0x8000:
            check(content == table, "Partition table differs")
        if address == 0xA00000:
            check(b"icon_codex.bin" in content, "Rebuild the Codex Monitor assets")
        name = f"{address:06x}-{path.name}"
        files[name] = content
        images.append(dict(offset=address, file=name, sha256=hashlib.sha256(content).hexdigest()))
    files["images.json"] = (
        json.dumps(dict(images=images, settings=manifest["flash_settings"]), indent=2) + "\n"
    ).encode()
    files["SHA256SUMS"] = "".join(
        f"{hashlib.sha256(data).hexdigest()}  {name}\n" for name, data in files.items()
    ).encode()
    tmp = target.with_suffix(".partial")
    with ZipFile(tmp, "w", compression=ZIP_DEFLATED) as archive:
        for name, data in files.items():
            archive.writestr("Stacky-K151/" + name, data)
    with ZipFile(tmp) as archive:
        check(archive.testzip() is None, "Corrupt zip")
    tmp.replace(target)
    print(target)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build-dir", type=Path, default=FIRMWARE / "build")
    package(parser.parse_args().build_dir)
