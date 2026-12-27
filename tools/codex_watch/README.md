# Stacky for Codex CLI

Run this on the Mac where Codex works. Use Python 3.9+. USB setup installs pyserial 3.5.
From the repository root, preview your sessions before connecting any hardware.

```sh
python3 tools/codex_watch/watch.py --list
python3 tools/codex_watch/watch.py --notify
```

The second command keeps a live terminal list and asks macOS to display a
notification when a monitored turn ends. Allow notifications if prompted.
Omit `--notify` for terminal only. Stop with Ctrl+C.

## Selection

The default is the most recent 15 non-archived threads,
excluding sources marked as subagents. This approximates open tabs.
Use `--limit 50 --list` to find older IDs. Repeat `--pin ID` for each
session to follow a fixed set instead. Resuming the same thread preserves
its ID. A new fork has a new ID. Archived threads disappear even if pinned.

**Status.** Working means Codex logged a turn start. Quiet means the log
hasn't changed for 15 minutes during that turn. Done means the turn ended,
which can include a question from Codex or a task that still needs work.
Stopped indicates an interruption. Failed requires an explicit failure event.
Unknown means no recognized event in the last 1 MiB of the log, or the
log is unavailable. There is no reliable percentage or open-tab signal here.
On first seeing a thread the monitor establishes a baseline without notifying.
It polls every half second with USB enabled and every two seconds otherwise.
Very short sessions may finish before the first observation. Simultaneous finishes share one alert.

**Data.** The monitor reads the newest numbered state database under
`CODEX_HOME` (default `~/.codex`) in SQLite read-only mode, prefers names in
`session_index.jsonl`, and follows local rollout logs. These internal formats
can change. Use `--home PATH` for a different Codex directory. The basic monitor works without an API key or changes to Codex settings. It cannot track
remote work absent from local logs.

## Needs you

A pending `request_user_input` or `request_permissions` function call in a
local session switches the badge to **Needs you**. A matching tool output
clears it. A turn ending or stopping also clears pending calls. Detection
depends on when the CLI writes its log. A question in a normal final
response still counts as Done. Log silence alone never triggers a glance.

### Optional CLI permission prompts

Some permission dialogs only appear through the Codex CLI
`PermissionRequest` hook. On a Mac with a compatible CLI, after installing
the login helper below, print the hook configuration in Terminal.

```sh
dir="$HOME/Library/Application Support/StackyCodexWatch"
"$dir/venv/bin/python" "$dir/approval_hook.py" --config
```

Review the output and merge its event entries into the `hooks` object in
`~/.codex/hooks.json` (or under your custom `CODEX_HOME`). If the file
doesn't exist, use the full printed JSON. Preserve any other hook handlers.
Restart the CLI and review the new commands in `/hooks`. The installer
doesn't modify your Codex settings. Remove those entries to disable them.

The hook makes no approval decisions. It stores only the current turn ID
in a per-session file under `$CODEX_HOME/stacky-requests` and ignores tool
arguments. Permission events can precede an automatic approval. The
indicator is best effort and may persist until the next PostToolUse,
Stop or new turn. No action on the robot can approve a command.

## Connect StackChan

### Build and flash

Use only an **M5Stack StackChan K151 with CoreS3 and 16 MB flash**. Installing
the firmware replaces the running image. Keep the head clear, use stable power
and save your original backup privately. Public builds have
[limited StackChan World integration](https://github.com/m5stack/StackChan/issues/134).

If you have an extracted firmware package, follow `START-HERE.txt` and skip the
build. To build from source, activate [ESP-IDF 6.1](https://docs.espressif.com/projects/esp-idf/en/v6.1/esp32s3/index.html)
and run these commands from the repository root.

```sh
cd firmware
python3 fetch_repos.py
idf.py build
python3 ../tools/stacky_flash/package.py
```

Extract `firmware/build/Stacky-K151.zip` on your Mac. Use Python 3.10+ for flashing.
Keep the extracted files together. Open Terminal inside the extracted `Stacky-K151`
folder, close serial monitors and connect only the K151 via its CoreS3 data port.
If upgrading a previous install, stop the login helper before flashing.

```sh
launchctl bootout "gui/$(id -u)/local.stacky.codex-watch"
```

Run `bash flash-mac.sh`. The script checks the images and device, then backs up
and verifies the full flash before prompting for `FLASH`. Confirm the model
yourself. Keep the cable connected through verification and restart.
See `START-HERE.txt` for same-device restore instructions. Backups can contain
credentials. Never upload them or share them with others.

### Start USB monitoring

On the Mac where you run Codex CLI, open Terminal in the repository root or
extracted `Stacky-K151` folder. **Flashing alone leaves the robot waiting for data.**
Install the helper once, or rerun it after an upgrade to restart it.

```sh
python3 tools/codex_watch/install_mac.py
```

This creates a virtual environment and copies the monitor under
`~/Library/Application Support/StackyCodexWatch`. It registers
`~/Library/LaunchAgents/local.stacky.codex-watch.plist` and starts monitoring
immediately. Pass `--pin` options to the installer to choose specific threads.
To stop it and remove the login item, run
`python3 tools/codex_watch/install_mac.py --remove`. The copied files remain.

Connect the CoreS3 native USB port with a data cable and allow the Mac
accessory prompt. Leave StackChan at its launcher. The helper listens
for a Stacky advertisement, opens **Codex Monitor**, then responds with
session data. Other foreground apps stay open. Swipe up from the bottom
to exit. To reopen while still plugged in, select **Codex Monitor** in the
launcher. No Wi-Fi or pairing code is needed for USB. Allow a few seconds
for boot and USB discovery.

### Troubleshooting

If Stacky keeps waiting for USB, check that `python3 tools/codex_watch/watch.py --list`
shows your sessions. Then run the installer above on the same Mac. A cable
that worked for flashing can stay plugged in.

The helper expects one Espressif USB Serial/JTAG device (303a:1001).
If several are connected, use the installer's `--serial-number NUMBER` option.
Use trusted devices only. The handshake identifies the protocol but does
not authenticate the hardware. Close other serial monitors and stop the
helper before flashing. If the Mac only charges StackChan, check the cable,
the port, and that USB Serial/JTAG is available to the firmware.
For foreground debugging use `python3 tools/codex_watch/watch.py --usb`
with pyserial installed and the login helper stopped.

For the separate **AI Agent** app, try **SETUP → Wi-Fi → Testing service**.
The Xiaozhi check tests access to its configuration endpoint. Voice sessions
require a separate connection and an initial server reply within 10 seconds.
Try another network if the test passes and voice keeps timing out.

### Wi-Fi fallback

Open Stacky and tap **Use Wi-Fi**. On the same trusted LAN, substitute the
shown address and code in the following command. A new code is generated
each time the app opens.

```sh
python3 tools/codex_watch/watch.py --robot 192.168.1.42 --code 012345
```

UDP port 47815 carries plaintext. The code filters accidental traffic.
Both transports send session titles (up to 36 characters, potentially
derived from prompts), status, counts, event timestamps, and the
code. They omit tool output, commands and thread IDs.

### Display

Five rows fit on screen. Drag the list vertically to browse the remaining
sessions. The most recently updated Codex thread is first. The scroll
position persists as the ordering changes. There is no timed paging.
The device accepts up to 30 threads. Each green segment represents one
working session. A new request triggers a 14-degree sideways glance and
return. The avatar looks to one side with a question mark. A completed
turn triggers a 10-degree nod and return, two avatar hops, and an
eight-second completion notice. Pending requests take priority after
the nod. Keep the head clear. Closely spaced events of the same kind
can share one movement. After ten seconds without data the view returns to waiting. The Mac must stay awake.

From a source checkout, run tests with `python3 -B -m unittest discover -s tools/codex_watch`.
The serial integration test requires pyserial.
