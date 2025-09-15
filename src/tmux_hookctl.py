#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import argparse, subprocess, sys, os, glob, shlex, yaml

LOG_PREFIX = "[tmux-hookctl]"

# 默认配置值
DEFAULT_LOG_GLOB = "/tmp/tmux-*.log"

def read_yaml(path, default):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return yaml.safe_load(f) or default
    except Exception:
        return default

def get_log_glob(settings_path="config/settings.yaml"):
    """从配置文件获取日志匹配模式"""
    settings = read_yaml(settings_path, {})
    return settings.get("logging", {}).get("log_glob", DEFAULT_LOG_GLOB)

def log(*args):
    print(LOG_PREFIX, *args, flush=True)

def run(cmd, check=True, capture=False, text=True):
    return subprocess.run(cmd, check=check, capture_output=capture, text=text)

def tmux_ok():
    try:
        run(["tmux", "-V"], check=True)
        return True
    except Exception:
        return False

def list_panes(all_sessions=True):
    fmt = "#{session_name}:#{window_index}.#{pane_index} #{pane_id} #{pane_active} #{pane_current_command}"
    args = ["tmux", "list-panes", "-a", "-F", fmt] if all_sessions else ["tmux", "list-panes", "-F", fmt]
    cp = run(args, capture=True)
    panes = []
    for line in cp.stdout.strip().splitlines():
        if not line.strip():
            continue
        parts = line.split(" ", 3)
        parts += [""] * (4 - len(parts))
        target, pid, active, cmd = parts
        panes.append({"target": target, "id": pid, "active": active, "cmd": cmd})
    return panes

def log_path_for(pane_id: str, log_glob=None) -> str:
    if log_glob is None:
        log_glob = get_log_glob()
    # 从log_glob中提取基础路径，假设格式为 "/tmp/tmux-*.log"
    base_path = log_glob.replace("*", "")
    return f"{base_path}{pane_id}.log"

def enable_pipe(pane: str, log_glob=None):
    log_path = log_path_for(pane, log_glob)
    cmd = ["tmux", "pipe-pane", "-o", "-t", pane, "cat > " + shlex.quote(log_path)]
    run(cmd)

def disable_pipe(pane: str):
    cmd = ["tmux", "pipe-pane", "-t", pane]
    run(cmd)

def find_logs(log_glob=None):
    if log_glob is None:
        log_glob = get_log_glob()
    mapping = {}
    for p in glob.glob(log_glob):
        bn = os.path.basename(p)
        if bn.startswith("tmux-") and bn.endswith(".log"):
            pane_id = bn[len("tmux-"):-len(".log")]
            mapping[pane_id] = p
    return mapping

def status(log_glob=None):
    panes = list_panes()
    logs = find_logs(log_glob)
    rows = []
    for p in panes:
        pane_id = p["id"]
        lp = logs.get(pane_id)
        piped = "ON " if lp else "OFF"
        size = os.path.getsize(lp) if lp and os.path.exists(lp) else 0
        rows.append((p["target"], pane_id, piped, size, p["cmd"]))
    if not rows:
        print("No panes found."); return
    w1 = max(len(r[0]) for r in rows)
    w2 = max(len(r[1]) for r in rows)
    print(f"{'TARGET'.ljust(w1)}  {'PANE'.ljust(w2)}  PIPE  LOG(B)   CMD")
    for r in rows:
        print(f"{r[0].ljust(w1)}  {r[1].ljust(w2)}  {r[2]:<4}  {str(r[3]).rjust(7)}  {r[4]}")

def tail_log(pane: str, log_glob=None):
    lp = log_path_for(pane, log_glob)
    if not os.path.exists(lp):
        log(f"log not found for {pane}: {lp}"); sys.exit(1)
    os.execvp("tail", ["tail", "-f", lp])

def resolve_targets(args_targets):
    all_panes = list_panes()
    id_map = {p["id"]: p for p in all_panes}
    tgt_map = {p["target"]: p for p in all_panes}
    out = []
    for t in args_targets:
        if t in id_map: out.append(t)
        elif t in tgt_map: out.append(tgt_map[t]["id"])
        else: log(f"target not found: {t}")
    return out

def clean_logs(log_glob=None):
    if log_glob is None:
        log_glob = get_log_glob()
    cnt = 0
    for p in glob.glob(log_glob):
        try: os.remove(p); cnt += 1
        except Exception: pass
    log(f"removed {cnt} log files")

def main():
    if not tmux_ok():
        log("tmux not found; install tmux and run inside tmux.")
        sys.exit(1)

    ap = argparse.ArgumentParser(prog="tmux-hookctl", description="Control tmux pipe-pane logs for tmux-hookd")
    ap.add_argument("--settings", default="config/settings.yaml", help="path to settings.yaml")
    sub = ap.add_subparsers(dest="cmd", required=True)

    sub.add_parser("list", help="list panes (all sessions)")
    sub.add_parser("status", help="show pipe status and log sizes")

    p_en = sub.add_parser("enable", help="enable pipe for given panes")
    p_en.add_argument("targets", nargs="+", help="pane ids (%3) or tmux targets (s:0.1)")

    sub.add_parser("enable-all", help="enable pipe for ALL panes")

    p_dis = sub.add_parser("disable", help="disable pipe for given panes")
    p_dis.add_argument("targets", nargs="+", help="pane ids (%3) or tmux targets (s:0.1)")

    sub.add_parser("disable-all", help="disable pipe for ALL panes")

    p_tail = sub.add_parser("tail", help="tail -f a pane log")
    p_tail.add_argument("target", help="pane id (%3) or tmux target (s:0.1)")

    sub.add_parser("clean-logs", help="remove /tmp/tmux-*.log files")

    args = ap.parse_args()
    
    # 获取日志配置
    log_glob = get_log_glob(args.settings)

    if args.cmd == "list":
        for p in list_panes():
            print(f"{p['target']}\t{p['id']}\tactive={p['active']}\tcmd={p['cmd']}")
        return

    if args.cmd == "status": return status(log_glob)

    if args.cmd == "enable":
        for pid in resolve_targets(args.targets):
            enable_pipe(pid, log_glob); log("enabled", pid, "->", log_path_for(pid, log_glob))
        return

    if args.cmd == "enable-all":
        for p in list_panes():
            enable_pipe(p["id"], log_glob); log("enabled", p["id"], "->", log_path_for(p["id"], log_glob))
        return

    if args.cmd == "disable":
        for pid in resolve_targets(args.targets):
            disable_pipe(pid); log("disabled", pid)
        return

    if args.cmd == "disable-all":
        for p in list_panes():
            disable_pipe(p["id"]); log("disabled", p["id"])
        return

    if args.cmd == "tail":
        pid = resolve_targets([args.target])[0]
        return tail_log(pid, log_glob)

    if args.cmd == "clean-logs": return clean_logs(log_glob)

if __name__ == "__main__":
    main()
