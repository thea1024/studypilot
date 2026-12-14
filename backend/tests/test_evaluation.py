from app.core.config import cfg
from app.evaluation.dataset import dataset, match
from app.evaluation.metrics import score
from app.models.db import chunks, rows, select
from app.services.seed import seed


def test_ablation_and_export(client, monkeypatch):
    monkeypatch.setattr(cfg, "seed_demo", True)
    seed()
    a = dataset("sample", "dev")
    b = dataset("sample", "test")
    assert (
        len(a) == 20
        and len(b) == 30
        and not set(x["question_id"] for x in a) & set(x["question_id"] for x in b)
    )
    hits = rows(select(chunks))
    assert all(any(match(e, h) for h in hits) for c in a + b for e in c["expected_evidence"])
    p = dict(course_id="sample", limit=4, kind="ablation")
    assert client.post("/api/eval/estimate", json=p).json()["upper"] == 0
    j = client.post("/api/eval", json=p).json()
    url = "/api/runs/" + j["id"]
    result = client.get(url).json()
    assert result["status"] == "completed" and result["done"] == 8
    assert set(result["metrics"]) == {"Dense", "Hybrid"}
    assert client.get(url + "/export?fmt=csv").text.count("\n") >= 9
    assert client.get(url + "/export").json()["results"] == result["results"]
    assert client.post("/api/eval", json={**p, "kind": "compare"}).status_code == 400
    r = client.post("/api/eval", json={**p, "kind": "enhanced"}).json()
    uri = "/api/runs/" + r["id"]
    assert client.put(uri + "/grade/0?correct=true").is_success
    assert client.get(uri).json()["metrics"]["C"]["human_accuracy"] == 1
    assert client.delete(uri).is_success


def test_no_credit_for_refusal():
    case = dict(
        expected_evidence=[],
        expected_answerability=False,
        question_type="outside",
        reference_answer="未知",
    )
    for arm in ["A", "C"]:
        s = score(case, arm, {"answer": "资料不足", "refusal_reason": "未找到依据"}, [])
        assert "recall" not in s and "faithfulness" not in s and s["correct_refusal"] == 1


def test_budget_and_remote_block(client, monkeypatch):
    monkeypatch.setattr(cfg, "seed_demo", True)
    seed()
    monkeypatch.setattr(cfg, "llm_provider", "compatible")
    monkeypatch.setattr(cfg, "llm_base_url", "https://example.invalid")
    monkeypatch.setattr(cfg, "llm_model", "fixture")
    p = dict(course_id="sample", kind="compare", limit=4, budget=0)
    assert client.post("/api/eval/estimate", json=p).json()["upper"] == 13
    assert client.post("/api/eval", json=p).status_code == 403
    assert client.post("/api/eval", json={**p, "consent": True}).status_code == 400
