class TmuxHook < Formula
  desc "tmux-hook: pipe-pane -> Python daemon -> send-keys"
  homepage "https://github.com/bright8192/tmux-codex-hook"
  version "0.1.0"
  license "MIT"

  def install
    # Install scripts into libexec then write wrapper to bin
    libexec.install Dir["*"]
    (bin/"tmux-hookctl").write <<~EOS
      #!/bin/bash
      exec python3 "#{libexec}/src/tmux_hookctl.py" "$@"
    EOS
    (bin/"tmux-hookd").write <<~EOS
      #!/bin/bash
      exec python3 "#{libexec}/src/tmux_hookd.py" --rules "#{libexec}/config/rules.yaml" --allow "#{libexec}/config/allowlist.yaml" "$@"
    EOS
    chmod 0755, bin/"tmux-hookctl"
    chmod 0755, bin/"tmux-hookd"
  end

  test do
    # basic presence test
    assert_match "tmux", shell_output("tmux -V") if which("tmux")
    assert_match "usage", shell_output("#{bin}/tmux-hookctl --help", 2)
  end
end
