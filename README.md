# tmux-hook

`tmux-hookd` + `tmux-hookctl`: use `tmux pipe-pane` to stream pane output → Python daemon analyzes → auto-inject input via `tmux send-keys`.

## Features
- Multi-pane watch with ring buffer
- YAML configuration system with hot-reload
- Regex triggers and denylist patterns
- Optional Ollama integration with strict allowlist
- Configurable cooldown to avoid echo re-trigger
- Per-pane inline toggle: `#hook:off` / `#hook:on`
- Flexible logging and performance settings

## Quickstart

```bash
# 1) Install (Python deps + user-level bin)
./install.sh

# 2) Enable pipe for target pane (write /tmp/tmux-%X.log)
tmux display-message -p '#{pane_id}'        # e.g. %3
tmux pipe-pane -o -t %3 'cat > /tmp/tmux-#{pane_id}.log'

# 3) Run daemon
python3 src/tmux_hookd.py --rules config/rules.yaml --allow config/allowlist.yaml --settings config/settings.yaml

# 4) Use controller
tmux-hookctl list
tmux-hookctl enable-all
tmux-hookctl status
tmux-hookctl tail %3
```

### Homebrew (local formula)
```bash
# Build from local source (no external URL needed)
brew install --formula Formula/tmux-hook.rb
# Upgrade (reinstall after edits)
brew reinstall --formula Formula/tmux-hook.rb
```

## Configuration

### Config Files
- `config/settings.yaml`: System settings (logging, performance, LLM config)
- `config/rules.yaml`: Regex triggers, denylist, LLM gates, per-pane overrides
- `config/allowlist.yaml`: Allowlist (enums + short token pattern)

### Key Settings
```yaml
# config/settings.yaml
logging:
  log_glob: "/tmp/tmux-*.log"    # Log file pattern
  ring_max_lines: 160            # Buffer size
  poll_interval: 0.12            # Polling frequency

injection:
  cooldown: 0.8                  # Injection cooldown
  context_max_chars: 1800        # LLM context limit

llm:
  ollama:
    url: "http://127.0.0.1:11434/api/generate"
    model: "qwen2.5:7b-instruct"
    timeout: 6
```

### Hot-reload
All configuration files support hot-reload - edits take effect automatically without restarting the daemon.

## Safety
- Prefer *rules first*, LLM only as a fallback
- Denylist blocks sensitive prompts (password/OTP/private key)
- Allowlist + length bound prevents long/multi-line/unsafe text
- Per-pane disable for production panes
- Configurable cooldown prevents echo loops

## Advanced Usage

### Custom Configuration
```bash
# Use custom config files
python3 src/tmux_hookd.py --rules my-rules.yaml --allow my-allowlist.yaml --settings my-settings.yaml

# Controller with custom settings
tmux-hookctl --settings my-settings.yaml status
```

### Performance Tuning
```yaml
# config/settings.yaml
logging:
  ring_max_lines: 320          # Larger buffer for complex outputs
  poll_interval: 0.05          # Faster polling for responsive input

injection:
  cooldown: 0.5                # Shorter cooldown for rapid interactions
  context_max_chars: 3000      # More context for LLM decisions
```

## Uninstall
```bash
./uninstall.sh
```

MIT License.
