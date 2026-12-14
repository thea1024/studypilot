"""Local supervisor. A failed service terminates only its own siblings."""

import os
import signal
import socket
import subprocess
import sys
import time

from app.core.config import ROOT, cfg

os.chdir(ROOT)
services = []


def start(*args):
    services.append(subprocess.Popen(args, start_new_session=True))


def available(port):
    with socket.socket() as sock:
        return sock.connect_ex(("127.0.0.1", port)) == 0


def stop(*args):
    raise KeyboardInterrupt


signal.signal(signal.SIGTERM, stop)
try:
    for port in (5173, 8000):
        if available(port):
            raise SystemExit(f"端口 {port} 已被占用，请检查已有服务")
    if (
        cfg.llm_provider == "compatible"
        and cfg.llm_base_url == "http://127.0.0.1:8081/v1"
        and cfg.llm_model == "Qwen2.5-1.5B-Instruct-4bit"
    ):
        if available(8081):
            raise SystemExit("8081 已被占用。请关闭先前模型进程再启动。")
        start(".venv-mlx/bin/python", "scripts/local_llm.py")
        for _ in range(180):
            if available(8081):
                break
            if services[0].poll() is not None:
                raise SystemExit("Qwen 启动失败，请检查 make local-model")
            time.sleep(0.5)
        else:
            raise SystemExit("模型启动超时")
    start(
        sys.executable,
        "-m",
        "uvicorn",
        "app.main:app",
        "--host",
        "127.0.0.1",
        "--port",
        "8000",
        "--no-access-log",
    )
    for _ in range(120):
        if available(8000):
            break
        if services[-1].poll() is not None:
            raise SystemExit("API 启动失败")
        time.sleep(0.5)
    start("npm", "--prefix", "frontend", "run", "dev")
    while all(p.poll() is None for p in services):
        time.sleep(0.75)
    raise SystemExit("一项服务异常退出，请检查上方错误")
except KeyboardInterrupt:
    pass
finally:
    for p in services:
        if p.poll() is None:
            try:
                os.killpg(p.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
    for p in services:
        try:
            p.wait(timeout=6)
        except subprocess.TimeoutExpired:
            p.kill()
