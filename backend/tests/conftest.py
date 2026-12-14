import os
import tempfile
from pathlib import Path

import pytest

temp = tempfile.TemporaryDirectory(prefix="studypilot-test-")
os.environ.update(
    DATA_DIR=temp.name,
    SEED_DEMO="false",
    EMBEDDING_PROVIDER="hash",
    LLM_PROVIDER="extract",
    OCR="false",
    ALLOW_REMOTE="false",
    LLM_API_KEY="",
    EMBEDDING_API_KEY="",
)
from fastapi.testclient import TestClient

from app.main import app
from app.models.db import engine, meta


@pytest.fixture()
def client():
    assert Path(temp.name).samefile(Path(engine.url.database).parent)
    meta.drop_all(engine)
    with TestClient(app) as c:
        yield c


@pytest.fixture()
def library(client):
    def add(name="数学", content="红杉考试时间为90分钟。向量的长度可以通过范数计算。", file="笔记.txt"):
        cid = client.post("/api/courses", json={"name": name}).json()["id"]
        if content:
            upload(client, cid, file, content)
        return cid

    return add


def upload(client, cid, name, data):
    r = client.post(f"/api/courses/{cid}/documents", files={"file": (name, data)})
    assert r.status_code == 200, r.text
    return client.get("/api/documents/" + r.json()["id"]).json()
