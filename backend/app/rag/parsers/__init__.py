import json
import subprocess
import sys
from pathlib import Path

from app.core.config import cfg


def parse(raw, ext):
    try:
        proc = subprocess.run(
            [sys.executable, Path(__file__).with_name("worker.py"), ext, str(int(cfg.ocr))],
            input=raw,
            capture_output=True,
            timeout=210,
            check=True,
            env={"PATH": "/usr/bin:/bin", "PYTHONUTF8": "1"},
        )
        result = json.loads(proc.stdout.decode().strip().splitlines()[-1])
    except (ValueError, IndexError, subprocess.SubprocessError) as e:
        raise ValueError("解析超时或无法读取，请拆分文档再试") from e
    if "error" in result:
        raise ValueError(result["error"])
    return result["units"], result["warnings"]
