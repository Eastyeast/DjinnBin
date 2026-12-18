#!/usr/bin/env bash
# Compatibility launcher for older desktop entries.
set -e
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
exec bash "$ROOT/Djinn Bin.sh" "$@"
