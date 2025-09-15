# tmux-hook 配置说明

## 配置文件结构

tmux-hook 使用三个主要的配置文件：

1. **`config/settings.yaml`** - 系统设置和参数
2. **`config/rules.yaml`** - 触发规则和LLM配置
3. **`config/allowlist.yaml`** - 允许的输入白名单

## 配置文件详解

### config/settings.yaml

这是新增的主配置文件，包含所有系统参数：

```yaml
# 日志相关配置
logging:
  log_glob: "/tmp/tmux-*.log"  # 日志文件匹配模式
  ring_max_lines: 160          # 环形缓冲区最大行数
  poll_interval: 0.12          # 轮询间隔（秒）

# 注入控制配置
injection:
  cooldown: 0.8                # 注入冷却时间（秒）
  context_max_chars: 1800      # LLM上下文最大字符数

# LLM配置
llm:
  ollama:
    url: "http://127.0.0.1:11434/api/generate"
    model: "qwen2.5:7b-instruct"
    timeout: 6
  prompt_sys: |
    You are a CLI co-pilot. If the program is clearly waiting for a SHORT input 
    (e.g., y/n, a small number, one word, short path), reply ONLY that input. 
    If not sure, reply EMPTY.
    Single-line only. No explanations.

# 默认配置
defaults:
  use_llm: false               # 默认是否使用LLM
  enabled: true                # 默认是否启用钩子
```

### config/rules.yaml

触发规则和LLM配置：

```yaml
# 全局LLM设置（可被per_pane配置覆盖）
use_llm: false

triggers:
  - name: confirm_yes
    pattern: '(^|\n)Are you sure.*\?\s*$'
    send: "yes\n"
  # ... 更多触发器

deny_patterns:
  - '(?i)password'
  # ... 更多拒绝模式

llm_gate_keywords:
  - 'Username:'
  # ... 更多LLM触发关键词

per_pane:
  "%3":
    enabled: true
    use_llm: false
  "%5":
    enabled: false
```

### config/allowlist.yaml

允许的输入白名单：

```yaml
enums:
  - "y"
  - "Y"
  - "yes"
  # ... 更多枚举值

short_token:
  max_len: 48
  charset_regex: '^[A-Za-z0-9._:/@+-]+$'
  auto_append_newline: true
```

## 配置优先级

1. **per_pane 配置** - 最高优先级，针对特定窗格
2. **rules.yaml 全局配置** - 中等优先级
3. **settings.yaml 默认配置** - 最低优先级

## 热重载

所有配置文件都支持热重载，修改配置文件后会自动重新加载，无需重启服务。

## 命令行参数

### tmux-hookd
- `--settings` - 指定settings.yaml路径（默认：config/settings.yaml）
- `--rules` - 指定rules.yaml路径（默认：config/rules.yaml）
- `--allow` - 指定allowlist.yaml路径（默认：config/allowlist.yaml）

### tmux-hookctl
- `--settings` - 指定settings.yaml路径（默认：config/settings.yaml）

## 配置示例

### 自定义日志路径
```yaml
# config/settings.yaml
logging:
  log_glob: "/var/log/tmux-*.log"
```

### 调整性能参数
```yaml
# config/settings.yaml
logging:
  ring_max_lines: 320          # 增加缓冲区大小
  poll_interval: 0.05          # 更频繁的轮询

injection:
  cooldown: 0.5                # 减少冷却时间
  context_max_chars: 3000      # 增加LLM上下文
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

## 故障排除

1. **配置文件格式错误** - 检查YAML语法
2. **配置不生效** - 确认文件路径正确
3. **热重载失败** - 检查文件权限和格式
