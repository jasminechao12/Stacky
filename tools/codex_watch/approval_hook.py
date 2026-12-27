"""Observe Codex approval requests without returning an approval decision."""
import json
import os
from pathlib import Path
import re
import shlex
import sys
import tempfile

EVENTS = ("PermissionRequest", "PostToolUse", "Stop", "UserPromptSubmit")


def record(directory, event):
    name = event.get("hook_event_name")
    session = event.get("session_id")
    turn = event.get("turn_id")
    if name not in EVENTS or not isinstance(session, str) or not re.fullmatch(r"[\w-]+", session):
        return
    path = directory / session
    if name == "PermissionRequest" and isinstance(turn, str) and turn:
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(mode="w", dir=directory, delete=False) as tmp:
            tmp.write(turn)
        os.replace(tmp.name, path)
    elif path.exists() and (name == "UserPromptSubmit" or path.read_text() == turn):
        path.unlink(missing_ok=True)


def main():
    if sys.argv[1:] == ["--config"]:
        command = shlex.join([sys.executable, str(Path(__file__).resolve())])
        handler = [{"hooks": [{"type": "command", "command": command}]}]
        print(json.dumps({"hooks": {name: handler for name in EVENTS}}, indent=2))
        return
    home = Path(os.environ.get("CODEX_HOME", "~/.codex")).expanduser()
    try:
        record(home / "stacky-requests", json.load(sys.stdin))
    except (OSError, ValueError, AttributeError):
        # Never interfere with Codex's normal approval flow.
        return


if __name__ == "__main__":
    main()
