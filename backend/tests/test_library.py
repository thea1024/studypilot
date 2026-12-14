import io

import pymupdf
import pytest
from conftest import upload
from docx import Document
from fastapi import HTTPException
from pptx import Presentation
from pptx.util import Inches

from app.core.config import MAX_BYTES, cfg
from app.models.db import chunks, engine, rows, select
from app.rag.indexing import register


def search(c, cid, q="向量", **config):
    r = c.post("/api/v1/retrieve", json={"course_id": cid, "question": q, "config": config})
    assert r.status_code == 200, r.text
    return r.json()


def test_crud_isolation_and_delete(client, library):
    a = library()
    b = library("文学", "飞鸟和落叶出现在这首诗的最后一节。")
    assert len(client.get("/api/home").json()["courses"]) == 2
    assert (
        client.put("/api/courses/" + b, json={"name": "诗歌", "exam_date": "2027-01-01"}).json()["name"]
        == "诗歌"
    )
    assert all(h["course_id"] == a for h in search(client, a)["hits"])
    assert not search(client, b, strategy="bm25")["hits"]
    engine.dispose()
    assert search(client, a)["hits"]
    key = search(client, a)["hits"][0]["document_id"]
    assert client.delete("/api/documents/" + key).is_success
    assert not search(client, a)["hits"]
    assert client.get("/api/documents/" + key + "/original").status_code == 404
    client.delete("/api/courses/" + b)
    assert not rows(select(chunks))
    assert client.get("/api/courses/" + b + "/documents").status_code == 404


def test_formats_and_retry(client, library):
    cid = library(content="")
    word = Document()
    word.add_paragraph("第一段")
    word.add_paragraph("第二段正文")
    word.add_table(1, 1).cell(0, 0).text = "表格数据"
    f = io.BytesIO()
    word.save(f)
    doc = upload(client, cid, "note.docx", f.getvalue())
    assert doc["status"] == "ready" and [u["page_or_section"] for u in doc["units"]] == [
        "段落 1",
        "段落 2",
        "表格 1",
    ]
    ppt = Presentation()
    ppt.slides.add_slide(ppt.slide_layouts[6])
    slide = ppt.slides.add_slide(ppt.slide_layouts[6])
    slide.shapes.add_textbox(*[Inches(1)] * 4).text = "幻灯片内容"
    f = io.BytesIO()
    ppt.save(f)
    assert upload(client, cid, "a.pptx", f.getvalue())["units"][1]["page_or_section"] == "幻灯片 2"
    pdf = pymupdf.open()
    pdf.new_page()
    pdf.new_page().insert_text((70, 80), "Optimization")
    parsed = upload(client, cid, "讲义.pdf", pdf.tobytes())
    assert (
        parsed["warnings"]
        and parsed["units"][1]["page"] == 2
        and "Optimization" in parsed["units"][1]["raw_text"]
    )
    assert client.get("/api/documents/" + parsed["id"] + "/original").content.startswith(b"%PDF")
    md = upload(client, cid, "a.md", "# 公式\n\n概率公式为 $P=A/B$。")
    assert md["chunks"] == 2
    assert client.post("/api/documents/" + md["id"] + "/retry").is_success
    assert client.get("/api/documents/" + md["id"]).json()["version"] == 2
    broken = upload(client, cid, "bad.pdf", b"no")
    assert broken["status"] == "failed"
    assert client.post("/api/documents/" + broken["id"] + "/retry").is_success
    assert client.get("/api/documents/" + broken["id"]).json()["status"] == "failed"


def test_dedupe_and_limits(client, library):
    cid = library(content="")
    upload(client, cid, "x.txt", "试验")
    url = f"/api/courses/{cid}/documents"
    assert client.post(url, files={"file": ("same.txt", "试验")}).status_code == 409
    assert client.post(url, files={"file": ("x.exe", "试验")}).status_code == 415
    with pytest.raises(HTTPException):
        register(cid, "x.txt", "其他资料", bytes(MAX_BYTES + 1))
    assert (
        client.post(
            "/api/courses", json={"name": "X"}, headers={"Origin": "https://elsewhere.invalid"}
        ).status_code
        == 403
    )
    assert client.get("/api/home", headers={"Host": "outside.invalid"}).status_code == 400


def test_experiment_versions_and_encoder_guard(client, library, monkeypatch):
    cid = library(content="向量空间是一个线性空间。" * 150)
    ids = [h["chunk_id"] for h in search(client, cid)["hits"]]
    for size in [256, 512, 1024]:
        result = search(client, cid, size=size, overlap=24, top_k=12)
        assert all(
            h["token_count"] <= size and h["index_version"].startswith("exp:") for h in result["hits"]
        )
    assert ids == [h["chunk_id"] for h in search(client, cid)["hits"]]
    assert (
        client.post(
            "/api/v1/retrieve",
            json={"course_id": cid, "question": "问题", "config": {"size": 128, "overlap": 127}},
        ).status_code
        == 422
    )
    monkeypatch.setattr(cfg, "embedding_provider", "bge")
    assert (
        client.post("/api/v1/retrieve", json={"course_id": cid, "question": "问题"}).status_code == 409
    )


@pytest.mark.parametrize("strategy", ["bm25", "dense", "hybrid"])
def test_routes(client, library, strategy):
    cid = library()
    res = search(client, cid, strategy=strategy, rerank=True)
    assert res["hits"] and res["tokens"] > 0
    assert next(s for s in res["stages"] if "查询向量" == s["name"])["status"] == (
        "skipped" if strategy == "bm25" else "ok"
    )
    assert res["stages"][-1]["status"] == "ok"


def test_persistence_across_python_processes(client, library):
    import os
    import subprocess
    import sys

    cid = library()
    command = """from app.models.db import init
from app.rag.pipeline import pipeline
import sys
init()
result,_,hits=pipeline(sys.argv[1],'向量的长度如何计算？')
assert hits and result['citations']
print('restored')"""
    out = subprocess.run(
        [sys.executable, "-c", command, cid],
        capture_output=True,
        text=True,
        env={**os.environ, "PYTHONPATH": str(__import__("pathlib").Path(__file__).resolve().parents[1])},
        timeout=15,
        check=True,
    )
    assert "restored" in out.stdout


def test_real_local_encoder(client, monkeypatch):
    import numpy as np

    from app.core.config import CACHE
    from app.rag.embedding import encode

    if not (CACHE / "bge/model.onnx").exists():
        pytest.skip("Optional local BGE not downloaded")
    monkeypatch.setattr(cfg, "embedding_provider", "bge")
    matrix, _ = encode(["什么是词频？", "词频统计词语出现的次数。", "海边的沙滩。"])
    assert matrix.shape == (3, 512)
    assert np.allclose(np.linalg.norm(matrix, axis=1), 1)
    assert matrix[0] @ matrix[1] > matrix[0] @ matrix[2]
