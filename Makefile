PREFIX ?= $(HOME)/.local
BIN    ?= $(PREFIX)/bin
PY     ?= python3

.PHONY: install uninstall run ctl deps brew

install: deps
	@mkdir -p $(BIN)
	@echo "Installing tmux-hookctl to $(BIN)"
	@printf '#!/usr/bin/env bash\nexec %s %s "$$@"\n' "$(PY)" "$(PWD)/src/tmux_hookctl.py" > $(BIN)/tmux-hookctl
	@chmod +x $(BIN)/tmux-hookctl
	@echo "Done. Ensure $(BIN) is in your $$PATH"

uninstall:
	@rm -f $(BIN)/tmux-hookctl
	@echo "Removed $(BIN)/tmux-hookctl"

deps:
	@$(PY) -m pip install --user -r requirements.txt

run:
	@$(PY) src/tmux_hookd.py --rules config/rules.yaml --allow config/allowlist.yaml

ctl:
	@$(PY) src/tmux_hookctl.py

brew:
	@brew install --formula Formula/tmux-hook.rb
