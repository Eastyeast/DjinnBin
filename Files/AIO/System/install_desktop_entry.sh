#!/usr/bin/env bash
# Compatibility entry point. Use Settings > Menu shortcut (Linux Only).
set -e
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
bash "$ROOT/Djinn Bin.sh" --setup-only
exec "$ROOT/.djinn-runtime/bin/python" -c 'import sys; sys.path.insert(0, sys.argv[1]); import aio_shortcuts; ok, message = aio_shortcuts.add(); print(message); sys.exit(not ok)' "$ROOT/Files/AIO/System"
