#!/usr/bin/env bash
set -euo pipefail
PREFIX="${PREFIX:-$HOME/.local}"
BIN="${BIN:-$PREFIX/bin}"
PY="${PY:-python3}"

echo "[install] installing deps…"
$PY -m pip install --user -r requirements.txt

echo "[install] installing tmux-hookctl -> $BIN"
mkdir -p "$BIN"
cat > "$BIN/tmux-hookctl" <<EOF
#!/usr/bin/env bash
exec $PY "$(cd "$(dirname "$0")"; pwd)/src/tmux_hookctl.py" "$@"
EOF
chmod +x "$BIN/tmux-hookctl"

echo "[install] done. ensure $BIN is in your PATH."
