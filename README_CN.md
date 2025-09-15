# tmux-hook

`tmux-hookd` + `tmux-hookctl`：使用 `tmux pipe-pane` 流式传输窗格输出 → Python守护进程分析 → 通过 `tmux send-keys` 自动注入输入。

## 功能特性
- 多窗格监控，带环形缓冲区
- YAML配置系统，支持热重载
- 正则表达式触发器和拒绝列表模式
- 可选的Ollama集成，带严格白名单
- 可配置的冷却时间，避免回显重触发
- 每窗格内联切换：`#hook:off` / `#hook:on`
- 灵活的日志记录和性能设置

## 快速开始

```bash
# 1) 安装（Python依赖 + 用户级二进制文件）
./install.sh

# 2) 为目标窗格启用管道（写入 /tmp/tmux-%X.log）
tmux display-message -p '#{pane_id}'        # 例如 %3
tmux pipe-pane -o -t %3 'cat > /tmp/tmux-#{pane_id}.log'

# 3) 运行守护进程
python3 src/tmux_hookd.py --rules config/rules.yaml --allow config/allowlist.yaml --settings config/settings.yaml

# 4) 使用控制器
tmux-hookctl list
tmux-hookctl enable-all
tmux-hookctl status
tmux-hookctl tail %3
```

### Homebrew（本地公式）
```bash
# 从本地源码构建（无需外部URL）
brew install --formula Formula/tmux-hook.rb
# 升级（编辑后重新安装）
brew reinstall --formula Formula/tmux-hook.rb
```

## 配置

### 配置文件
- `config/settings.yaml`：系统设置（日志、性能、LLM配置）
- `config/rules.yaml`：正则表达式触发器、拒绝列表、LLM门控、每窗格覆盖
- `config/allowlist.yaml`：白名单（枚举 + 短令牌模式）

### 关键设置
```yaml
# config/settings.yaml
logging:
  log_glob: "/tmp/tmux-*.log"    # 日志文件模式
  ring_max_lines: 160            # 缓冲区大小
  poll_interval: 0.12            # 轮询频率

injection:
  cooldown: 0.8                  # 注入冷却时间
  context_max_chars: 1800        # LLM上下文限制

llm:
  ollama:
    url: "http://127.0.0.1:11434/api/generate"
    model: "qwen2.5:7b-instruct"
    timeout: 6
```

### 热重载
所有配置文件都支持热重载 - 编辑后自动生效，无需重启守护进程。

## 安全特性
- 优先使用*规则*，LLM仅作为后备
- 拒绝列表阻止敏感提示（密码/OTP/私钥）
- 白名单 + 长度限制防止长/多行/不安全文本
- 生产窗格可禁用
- 可配置冷却时间防止回显循环

## 高级用法

### 自定义配置
```bash
# 使用自定义配置文件
python3 src/tmux_hookd.py --rules my-rules.yaml --allow my-allowlist.yaml --settings my-settings.yaml

# 控制器使用自定义设置
tmux-hookctl --settings my-settings.yaml status
```

### 性能调优
```yaml
# config/settings.yaml
logging:
  ring_max_lines: 320          # 复杂输出的更大缓冲区
  poll_interval: 0.05          # 更快轮询以获得响应式输入

injection:
  cooldown: 0.5                # 快速交互的较短冷却时间
  context_max_chars: 3000      # LLM决策的更多上下文
```

## 配置示例

### 自定义日志路径
```yaml
# config/settings.yaml
logging:
  log_glob: "/var/log/tmux-*.log"
```

### 使用不同的LLM模型
```yaml
# config/settings.yaml
llm:
  ollama:
    url: "http://192.168.1.100:11434/api/generate"
    model: "llama2:7b"
    timeout: 10
```

### 规则配置示例
```yaml
# config/rules.yaml
use_llm: false

triggers:
  - name: confirm_yes
    pattern: '(^|\n)Are you sure.*\?\s*$'
    send: "yes\n"
  - name: continue_Y
    pattern: '(^|\n)Continue\?\s*\[Y/n\]\s*$'
    send: "Y\n"

deny_patterns:
  - '(?i)password'
  - '(?i)passphrase'
  - '(?i)2fa|otp|totp'

per_pane:
  "%3":
    enabled: true
    use_llm: false
  "%5":
    enabled: false
```

## 控制器命令

```bash
# 列出所有窗格
tmux-hookctl list

# 显示管道状态和日志大小
tmux-hookctl status

# 为指定窗格启用管道
tmux-hookctl enable %3 %5

# 为所有窗格启用管道
tmux-hookctl enable-all

# 为指定窗格禁用管道
tmux-hookctl disable %3

# 为所有窗格禁用管道
tmux-hookctl disable-all

# 实时查看窗格日志
tmux-hookctl tail %3

# 清理所有日志文件
tmux-hookctl clean-logs
```

## 故障排除

### 常见问题

1. **守护进程无法启动**
   - 检查tmux是否已安装并运行
   - 确认配置文件路径正确
   - 检查Python依赖是否已安装

2. **配置不生效**
   - 确认YAML语法正确
   - 检查文件权限
   - 查看守护进程日志输出

3. **LLM不响应**
   - 确认Ollama服务正在运行
   - 检查模型是否已下载
   - 验证URL和端口配置

4. **输入注入失败**
   - 检查窗格ID是否正确
   - 确认管道已启用
   - 查看白名单配置

### 调试技巧

```bash
# 查看守护进程日志
python3 src/tmux_hookd.py --rules config/rules.yaml --allow config/allowlist.yaml

# 实时监控窗格输出
tmux-hookctl tail %3

# 检查配置加载
python3 -c "
import sys, os
sys.path.insert(0, 'src')
from tmux_hookd import ConfigCenter
cfg = ConfigCenter('config/rules.yaml', 'config/allowlist.yaml', 'config/settings.yaml')
print('配置加载成功')
"
```

## 卸载
```bash
./uninstall.sh
```

## 许可证
MIT许可证。
