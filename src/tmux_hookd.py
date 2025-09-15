#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import argparse, glob, os, re, time, subprocess, threading
from collections import deque
from typing import Dict, List
import yaml
try:
    import requests
except:
    requests = None

LOG_PREFIX = "[tmux-hookd]"

# 默认配置值（如果配置文件不存在时使用）
DEFAULT_CONFIG = {
    "logging": {
        "log_glob": "/tmp/tmux-*.log",
        "ring_max_lines": 160,
        "poll_interval": 0.12
    },
    "injection": {
        "cooldown": 0.8,
        "context_max_chars": 1800
    },
    "llm": {
        "ollama": {
            "url": "http://127.0.0.1:11434/api/generate",
            "model": "qwen2.5:7b-instruct",
            "timeout": 6
        },
        "prompt_sys": (
            "You are a CLI co-pilot. If the program is clearly waiting for a SHORT input "
            "(e.g., y/n, a small number, one word, short path), reply ONLY that input. "
            "If not sure, reply EMPTY.\nSingle-line only. No explanations."
        )
    },
    "defaults": {
        "use_llm": False,
        "enabled": True
    }
}

def log(*args):
    print(LOG_PREFIX, *args, flush=True)

def read_yaml(path, default):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return yaml.safe_load(f) or default
    except Exception:
        return default

def tmux_send_keys(pane_id: str, text: str):
    try:
        subprocess.run(["tmux", "send-keys", "-t", pane_id, text], check=True)
        if not text.endswith("\n"):
            subprocess.run(["tmux", "send-keys", "-t", pane_id, "C-m"], check=True)
    except Exception as e:
        log("send-keys error:", e)

class ConfigCenter:
    def __init__(self, rules_path: str, allow_path: str, settings_path: str = "config/settings.yaml"):
        self.rules_path = rules_path
        self.allow_path = allow_path
        self.settings_path = settings_path
        self._rules_mtime = 0
        self._allow_mtime = 0
        self._settings_mtime = 0
        self.rules = {}
        self.allow = {}
        self.settings = DEFAULT_CONFIG.copy()
        self.load(force=True)

    def load(self, force=False):
        changed = False
        rm = os.path.getmtime(self.rules_path) if os.path.exists(self.rules_path) else 0
        am = os.path.getmtime(self.allow_path) if os.path.exists(self.allow_path) else 0
        sm = os.path.getmtime(self.settings_path) if os.path.exists(self.settings_path) else 0
        
        if force or rm != self._rules_mtime:
            self.rules = read_yaml(self.rules_path, {})
            self._rules_mtime = rm
            changed = True
            log("rules reloaded")
        if force or am != self._allow_mtime:
            self.allow = read_yaml(self.allow_path, {})
            self._allow_mtime = am
            changed = True
            log("allowlist reloaded")
        if force or sm != self._settings_mtime:
            self.settings = read_yaml(self.settings_path, DEFAULT_CONFIG)
            self._settings_mtime = sm
            changed = True
            log("settings reloaded")
        return changed

    def per_pane_cfg(self, pane_id: str) -> dict:
        pp = (self.rules or {}).get("per_pane", {}) or {}
        return pp.get(pane_id, {})

    def enabled_for(self, pane_id: str) -> bool:
        sub = self.per_pane_cfg(pane_id)
        if "enabled" in sub:
            return bool(sub["enabled"])
        return True

    def use_llm_for(self, pane_id: str) -> bool:
        sub = self.per_pane_cfg(pane_id)
        if "use_llm" in sub:
            return bool(sub["use_llm"])
        return bool((self.rules or {}).get("use_llm", self.settings["defaults"]["use_llm"]))
    
    def get_setting(self, path: str, default=None):
        """获取配置设置，支持点号分隔的路径，如 'logging.log_glob'"""
        keys = path.split('.')
        value = self.settings
        try:
            for key in keys:
                value = value[key]
            return value
        except (KeyError, TypeError):
            return default

def discover_logs(explicit_logs: List[str], cfg: ConfigCenter) -> Dict[str, str]:
    log_glob = cfg.get_setting('logging.log_glob', DEFAULT_CONFIG["logging"]["log_glob"])
    paths = explicit_logs if explicit_logs else glob.glob(log_glob)
    mapping = {}
    for p in paths:
        bn = os.path.basename(p)
        m = re.match(r"tmux-(%[\w-]+)\.log$", bn)
        pane_id = m.group(1) if m else os.path.splitext(bn)[0].replace("tmux-", "")
        mapping[pane_id] = p
    return mapping

def valid_by_allowlist(text: str, allow: dict) -> bool:
    t = (text or "").strip()
    if not t:
        return False
    enums = allow.get("enums", []) or []
    if t in enums:
        return True
    short = allow.get("short_token", {}) or {}
    max_len = int(short.get("max_len", 48))
    charset = short.get("charset_regex", r"^[A-Za-z0-9._:/@+-]+$")
    if len(t) <= max_len and re.match(charset, t):
        return True
    return False

def normalize_llm_answer(text: str, allow: dict) -> str:
    t = (text or "").strip()
    t = t.splitlines()[0] if "\n" in t else t
    t = t.strip("`").strip()
    if not t or not valid_by_allowlist(t, allow):
        return ""
    if (allow.get("short_token", {}) or {}).get("auto_append_newline", True):
        t += "\n"
    return t

def contains_any(haystack: str, words: List[str]) -> bool:
    return any(w in haystack for w in (words or []))

def matches_any(haystack: str, patterns: List[str], flags=re.MULTILINE) -> bool:
    return any(re.search(p, haystack, flags=flags) for p in (patterns or []))

def recent_tail(text: str, max_chars: int) -> str:
    return text[-max_chars:] if len(text) > max_chars else text

def ollama_decide(context_text: str, cfg: ConfigCenter) -> str:
    if requests is None:
        return ""
    
    url = cfg.get_setting('llm.ollama.url')
    model = cfg.get_setting('llm.ollama.model')
    timeout = cfg.get_setting('llm.ollama.timeout')
    prompt_sys = cfg.get_setting('llm.prompt_sys')
    
    payload = {
        "model": model,
        "prompt": f"{prompt_sys}\\n\\nRecent output:\\n{context_text}\\n\\nYour short reply:",
        "stream": False,
        "options": {"temperature": 0.1}
    }
    try:
        r = requests.post(url, json=payload, timeout=timeout)
        r.raise_for_status()
        return (r.json().get("response") or "").strip()
    except Exception as e:
        log("ollama error:", e); return ""

class PaneWatcher(threading.Thread):
    def __init__(self, pane_id: str, path: str, cfg: ConfigCenter, from_start=False):
        super().__init__(daemon=True)
        self.pane_id = pane_id
        self.path = path
        self.cfg = cfg
        self.from_start = from_start
        self.stop_flag = False
        ring_max_lines = cfg.get_setting('logging.ring_max_lines', DEFAULT_CONFIG["logging"]["ring_max_lines"])
        self.ring = deque(maxlen=ring_max_lines)
        self.last_inject_ts = 0.0
        self.paused = False

    def run(self):
        log(f"watching {self.pane_id} @ {self.path}")
        with open(self.path, "r", encoding="utf-8", errors="ignore") as f:
            if not self.from_start:
                f.seek(0, os.SEEK_END)
            buf = ""
            while not self.stop_flag:
                self.cfg.load()  # hot reload
                chunk = f.read()
                if not chunk:
                    poll_interval = self.cfg.get_setting('logging.poll_interval', DEFAULT_CONFIG["logging"]["poll_interval"])
                    time.sleep(poll_interval); continue
                buf += chunk
                lines = buf.splitlines(True)
                if lines and not lines[-1].endswith("\\n"):
                    complete, buf = lines[:-1], lines[-1]
                else:
                    complete, buf = lines, ""
                for ln in complete:
                    self.ring.append(ln)
                self.process_text("".join(self.ring))

    def process_text(self, text: str):
        cooldown = self.cfg.get_setting('injection.cooldown', DEFAULT_CONFIG["injection"]["cooldown"])
        if time.time() - self.last_inject_ts < cooldown: return
        if not self.cfg.enabled_for(self.pane_id): return
        if self.paused: return

        if "#hook:off" in text:
            self.paused = True; log(f"{self.pane_id} paused via inline"); return
        if "#hook:on" in text:
            self.paused = False; log(f"{self.pane_id} resumed via inline"); return

        rules = self.cfg.rules
        if matches_any(text, rules.get("deny_patterns", []), flags=re.IGNORECASE):
            return

        for trig in (rules.get("triggers") or []):
            pat, send = trig.get("pattern"), trig.get("send")
            if pat and send and re.search(pat, text, flags=re.MULTILINE):
                self.inject(send, reason=f"trigger:{trig.get('name') or pat}")
                return

        if self.cfg.use_llm_for(self.pane_id) and contains_any(text, rules.get("llm_gate_keywords", [])):
            context_max_chars = self.cfg.get_setting('injection.context_max_chars', DEFAULT_CONFIG["injection"]["context_max_chars"])
            ctx = recent_tail(text, context_max_chars)
            ans = ollama_decide(ctx, self.cfg)
            ans = normalize_llm_answer(ans, self.cfg.allow)
            if ans:
                self.inject(ans, reason="ollama")

    def inject(self, payload: str, reason: str):
        log(f"inject -> {self.pane_id} ({reason}): {repr(payload)}")
        tmux_send_keys(self.pane_id, payload)
        self.last_inject_ts = time.time()

def main():
    ap = argparse.ArgumentParser(description="tmux-hookd (tmux pipe-pane -> rule/LLM -> send-keys)")
    ap.add_argument("--logs", action="append", default=[], help="explicit log path(s)")
    ap.add_argument("--rules", default="config/rules.yaml", help="path to rules.yaml")
    ap.add_argument("--allow", default="config/allowlist.yaml", help="path to allowlist.yaml")
    ap.add_argument("--settings", default="config/settings.yaml", help="path to settings.yaml")
    ap.add_argument("--from-start", action="store_true", help="read logs from beginning")
    args = ap.parse_args()

    cfg = ConfigCenter(args.rules, args.allow, args.settings)
    mapping = discover_logs(args.logs, cfg)
    if not mapping:
        log_glob = cfg.get_setting('logging.log_glob', DEFAULT_CONFIG["logging"]["log_glob"])
        log(f"no logs found. run: tmux pipe-pane -o -t <pane> 'cat > {log_glob.replace('*', '#{pane_id}')}'"); return

    watchers = []
    for pane_id, path in mapping.items():
        w = PaneWatcher(pane_id, path, cfg, from_start=args.from_start)
        w.start(); watchers.append(w)

    try:
        while True: time.sleep(1)
    except KeyboardInterrupt:
        for w in watchers: w.stop_flag = True
        log("stopped.")

if __name__ == "__main__":
    main()
