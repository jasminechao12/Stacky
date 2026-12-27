#!/bin/bash
set -eu
cd "$(dirname "$0")"
if [ "$(uname -s)" != Darwin ]; then
    echo "Use this helper on your Mac."
    exit 1
fi
shasum -a 256 -c SHA256SUMS
python3 -c 'import sys; sys.exit("Install Python 3.10 or newer from python.org first.") if sys.version_info < (3,10) else None'
venv="$HOME/Library/Application Support/StackyFlasher/venv"
python3 -m venv "$venv"
"$venv/bin/python" -m pip --disable-pip-version-check install --quiet esptool==5.7.0
exec "$venv/bin/python" flash.py "$@"
