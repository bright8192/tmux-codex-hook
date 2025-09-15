#!/usr/bin/env bash
set -euo pipefail
for pid in $(tmux list-panes -a -F '#{pane_id}'); do
  tmux pipe-pane -o -t "$pid" 'cat > /tmp/tmux-#{pane_id}.log'
  echo "enabled $pid -> /tmp/tmux-$pid.log"
done
