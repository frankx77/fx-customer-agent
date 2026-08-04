# -*- coding: utf-8 -*-
"""一键启动：3 个 MCP Server + Agent（Ctrl+C 全部停止）。

用法：
    python run_all.py                        # 起全部（默认 agent :8765）
    python run_all.py --agent-port 8001      # agent 换端口（如调试 /docs）
    python run_all.py --agent-port 8001 --reload   # agent 热重载（开发模式）
    python run_all.py --agent-only           # 只起 agent（假定 MCP server 已在跑）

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
ROOT = os.path.dirname(os.path.abspath(__file__))   # backend/
PROJECT_ROOT = os.path.dirname(ROOT)                # monorepo 根（.venv 在此）
DEFAULT_AGENT_PORT = 8765


def _venv_python():
    """优先使用项目虚拟环境 .venv 的 python（兼容 Windows/Linux）。

    .venv 统一放 monorepo 根目录（gitignore 忽略），backend/ 与根目录都找。
    调用者可能用任意 python（如 Anaconda base）执行本脚本，而项目依赖
    都装在 .venv 里——子进程必须用 .venv 的 python，否则报 No module named uvicorn。
    """
    for base in (PROJECT_ROOT, ROOT):
        for candidate in (
            os.path.join(base, ".venv", "Scripts", "python.exe"),  # Windows
            os.path.join(base, ".venv", "bin", "python"),          # Linux/macOS
        ):
            if os.path.exists(candidate):
                return candidate
    return sys.executable  # 找不到 .venv 时回退调用者环境


PYTHON = _venv_python()


def _uvicorn_cmd(module, port, reload=False):
    cmd = [
        PYTHON, "-m", "uvicorn",
        module, "--host", "127.0.0.1", "--port", str(port),
    ]
    if reload:
        cmd.append("--reload")
    return cmd


def main():
    parser = argparse.ArgumentParser(description="一键启动客服 Agent 全链路")
    parser.add_argument("--agent-only", action="store_true", help="只启动 agent（MCP server 需已在运行）")
    parser.add_argument("--agent-port", type=int, default=DEFAULT_AGENT_PORT,
                        help=f"agent 端口（默认 {DEFAULT_AGENT_PORT}）")
    parser.add_argument("--reload", action="store_true", help="agent 开启热重载（开发调试用）")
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

        print(f"[run_all] 启动 agent :{args.agent_port}"
              f"{'（--reload 热重载）' if args.reload else ''}")
        procs.append(subprocess.Popen(
            _uvicorn_cmd("app:app", args.agent_port, reload=args.reload),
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
