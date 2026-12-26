#!/bin/sh
# Headless Kodi test harness. See tools/README.md.
exec python3 -B "$(dirname "$(readlink -f "$0")")/kodi_test.py" "$@"
