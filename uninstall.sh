#!/usr/bin/env bash
set -euo pipefail
PREFIX="${PREFIX:-$HOME/.local}"
BIN="${BIN:-$PREFIX/bin}"

rm -f "$BIN/tmux-hookctl" || true
echo "[uninstall] removed $BIN/tmux-hookctl"
