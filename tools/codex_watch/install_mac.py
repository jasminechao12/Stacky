"""Install the optional read-only USB monitor for the current macOS user."""
import os
from pathlib import Path
import plistlib
import shutil
import subprocess
import sys

LABEL = "local.stacky.codex-watch"
ROOT = Path.home() / "Library/Application Support/StackyCodexWatch"
PLIST = Path.home() / "Library/LaunchAgents" / (LABEL + ".plist")


def main():
    if sys.platform != "darwin":
        raise SystemExit("Run on the Mac that hosts your Codex sessions.")
    domain = f"gui/{os.getuid()}"
    remove = sys.argv[1:] == ["--remove"]
    if not remove:
        ROOT.mkdir(parents=True, exist_ok=True)
        PLIST.parent.mkdir(parents=True, exist_ok=True)
        python = ROOT / "venv/bin/python"
        subprocess.run([sys.executable, "-m", "venv", ROOT / "venv"], check=True)
        subprocess.run([python, "-m", "pip", "install", "pyserial==3.5"], check=True)
        for name in ["watch.py", "usb_link.py", "approval_hook.py"]:
            shutil.copyfile(Path(__file__).with_name(name), ROOT / name)
        args = [str(python), str(ROOT / "watch.py"), "--usb", *sys.argv[1:]]
        subprocess.run([*args, "--list"], check=True, stdout=subprocess.DEVNULL)
    if PLIST.exists():
        subprocess.run(["launchctl", "bootout", domain, str(PLIST)], check=False)
        PLIST.unlink()
    if remove:
        print("Login helper removed. Optional files remain in", ROOT)
        return
    config = dict(Label=LABEL, ProgramArguments=args, RunAtLoad=True,
                  KeepAlive=True, ThrottleInterval=10, ProcessType="Background",
                  EnvironmentVariables={"CODEX_HOME": os.getenv("CODEX_HOME", str(Path.home()/".codex"))})
    PLIST.write_bytes(plistlib.dumps(config))
    subprocess.run(["launchctl", "bootstrap", domain, str(PLIST)], check=True)
    print("Codex Watch is running. Connect StackChan by USB.")


if __name__ == "__main__":
    main()
