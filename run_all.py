# -*- coding: utf-8 -*-
"""一键启动：3 个 MCP Server + Agent（Ctrl+C 全部停止）。

用法：
    python run_all.py               # 起全部（3 server + agent）
    python run_all.py --agent-only  # 只起 agent（假定 MCP server 已在跑）

子进程输出直接透传到终端，便于观察各服务日志。
"""
import argparse
import os
import signal
import subprocess
import sys
import time

import config

PYTHON = sys.executable
ROOT = os.path.dirname(os.path.abspath(__file__))


def _uvicorn_cmd(module, port):
    return [
        PYTHON, "-m", "uvicorn",
        module, "--host", "127.0.0.1", "--port", str(port),
    ]


def main():
    parser = argparse.ArgumentParser(description="一键启动客服 Agent 全链路")
    parser.add_argument("--agent-only", action="store_true", help="只启动 agent（MCP server 需已在运行）")
    args = parser.parse_args()

    procs = []
    try:
        if not args.agent_only:
            for name, module in config.MCP_SERVER_MODULES.items():
                port = config.MCP_SERVER_PORTS[name]
                print(f"[run_all] 启动 {name} :{port}")
                procs.append(subprocess.Popen(
                    _uvicorn_cmd(module, port),
                    cwd=ROOT,
                ))

        agent_port = 8765
        print(f"[run_all] 启动 agent :{agent_port}")
        procs.append(subprocess.Popen(
            _uvicorn_cmd("app:app", agent_port),
            cwd=ROOT,
        ))

        print("[run_all] 全部启动，Ctrl+C 停止")
        while True:
            time.sleep(1)
            for p in procs:
                if p.poll() is not None:
                    print(f"[run_all] 进程 {p.args[1:]} 退出码 {p.returncode}，停止全部")
                    raise KeyboardInterrupt
    except KeyboardInterrupt:
        pass
    finally:
        for p in procs:
            if p.poll() is None:
                p.send_signal(signal.CTRL_BREAK_EVENT if os.name == "nt" else signal.SIGTERM)
        for p in procs:
            try:
                p.wait(timeout=5)
            except Exception:
                p.kill()
        print("[run_all] 全部停止")


if __name__ == "__main__":
    main()
