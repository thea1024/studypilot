"""Serve a real production bundle and API against an isolated, disposable fixture."""

import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import uvicorn
from fastapi.staticfiles import StaticFiles

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "backend"))
with TemporaryDirectory(prefix="studypilot-browser-") as tmp:
    os.environ.update(
        DATA_DIR=tmp,
        SEED_DEMO="true",
        EMBEDDING_PROVIDER="hash",
        LLM_PROVIDER="extract",
        ALLOW_REMOTE="false",
        OCR="false",
        EVAL_MODEL="",
        LLM_MODEL="",
    )
    from app.main import app

    app.mount("/", StaticFiles(directory=root / "frontend/dist", html=True))
    uvicorn.run(app, host="127.0.0.1", port=8001, access_log=False)
