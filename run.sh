#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")"
if [ ! -x .venv/bin/python ]; then
    echo "Please run ./install.sh first." >&2
    exit 1
fi
exec .venv/bin/python main.py "$@"
