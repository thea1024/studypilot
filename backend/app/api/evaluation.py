import csv
import hashlib
import io
import json
from typing import Literal

from fastapi import APIRouter, BackgroundTasks, HTTPException, Response
from pydantic import Field

from app.core.config import ROOT, cfg
from app.evaluation.dataset import dataset
from app.evaluation.metrics import KEYS, aggregate
from app.evaluation.runner import gate, run, snapshot
from app.models.db import change, get, insert, rows, runs, select
from app.providers.compatible import remote
from app.rag.compound import decompose
from app.rag.embedding import identity
from app.schemas.inputs import Config, Input

router = APIRouter()


class Plan(Input):
    course_id: str
    split: Literal["dev", "test"] = "dev"
    kind: Literal["compare", "ablation", "enhanced"] = "ablation"
    limit: int = Field(50, ge=1, le=200)
    budget: int = Field(100, ge=0, le=5000)
    consent: bool = False
    threshold: float = Field(0.35, ge=0.05, le=1)
    top_k: int = Field(5, ge=1, le=20)


def resolve(p):
    try:
        cases = dataset(p.course_id, p.split)[: p.limit]
    except ValueError:
        raise HTTPException(422, "请检查题库格式和标注状态") from None
    arms = {"compare": ["A", "B", "C"], "ablation": ["Dense", "Hybrid"], "enhanced": ["C"]}[p.kind]
    model = (cfg.eval_model or cfg.llm_model) if cfg.llm_provider == "compatible" else ""
    chats = (3 if p.kind == "compare" else 1 if p.kind == "enhanced" else 0) if model else 0
    embeds = (1 if p.kind == "enhanced" else 2) if cfg.encoder == "compatible" else 0
    external = (bool(chats) and remote(cfg.llm_base_url)) or (
        bool(embeds) and remote(cfg.embedding_base_url)
    )
    count = len(cases)
    upper = (embeds + chats) * count + int(bool(embeds)) + int(bool(chats)) if count else 0
    extra = sum(bool(decompose(c["question"])) for c in cases) if "C" in arms else 0
    upper += extra * (int(bool(chats)) + int(bool(embeds)))
    info = dict(
        arms=arms,
        model=model,
        encoder=identity(),
        upper=upper,
        external=external,
        count=count,
        max_budget=cfg.eval_max_requests,
        documents=snapshot(p.course_id),
        timeout=cfg.timeout_seconds,
        retries=0,
        concurrency=1,
        temperature=0,
        prices=[cfg.input_usd_per_million, cfg.output_usd_per_million, cfg.embedding_usd_per_million],
        dataset_sha256=hashlib.sha256(json.dumps(cases, sort_keys=True).encode()).hexdigest(),
        prompt=(ROOT / "prompts/grounded.txt").read_text(),
        scorer="rules-v1",
        pipeline_version="1.3",
        max_completion_tokens={"A": 200, "B": 200, "C": 72},
        pipeline_sha256=hashlib.sha256(
            b"".join(f.read_bytes() for f in sorted((ROOT / "backend/app/rag").rglob("*.py")))
        ).hexdigest(),
        retrieval=Config(top_k=p.top_k, threshold=p.threshold).model_dump(),
        **p.model_dump(),
    )
    return cases, info


@router.post("/eval/estimate")
def estimate(p: Plan):
    return resolve(p)[1]


@router.post("/eval")
def submit(p: Plan, tasks: BackgroundTasks):
    cases, conf = resolve(p)
    if not cases:
        raise HTTPException(400, "本课程所选划分尚无题库")
    if p.kind == "compare" and not conf["model"]:
        raise HTTPException(400, "三组对照需要已配置的生成模型")
    if conf["external"] and not p.consent:
        raise HTTPException(403, "请明确授权外部 API 实验")
    if conf["upper"] > min(p.budget, cfg.eval_max_requests):
        raise HTTPException(400, "预计请求超过预算上限")
    if not gate.acquire(blocking=False):
        raise HTTPException(409, "已有评测在运行")
    try:
        job = insert(
            runs,
            course_id=p.course_id,
            status="running",
            config=conf,
            total=len(cases) * len(conf["arms"]),
        )
        tasks.add_task(run, job["id"], cases)
        return job
    except Exception:
        gate.release()
        raise


@router.get("/courses/{cid}/runs")
def listing(cid: str):
    return rows(
        select(runs.c.id, runs.c.created_at, runs.c.status, runs.c.done, runs.c.total, runs.c.config)
        .where(runs.c.course_id == cid)
        .order_by(runs.c.created_at.desc())
    )


@router.get("/runs/{key}")
def detail(key: str):
    return get(runs, key)


@router.put("/runs/{key}/grade/{index}")
def grade(key: str, index: int, correct: bool):
    r = get(runs, key)
    if (
        r["status"] != "completed"
        or not 0 <= index < len(r["results"])
        or not r["results"][index]["answer"]
    ):
        raise HTTPException(400, "仅能复核已完成的回答")
    r["results"][index]["scores"]["human_accuracy"] = int(correct)
    change(runs, key, results=r["results"], metrics=aggregate(r["results"]))
    return {"ok": True}


@router.delete("/runs/{key}")
def remove(key: str):
    from app.models.db import engine

    with engine.begin() as db:
        db.execute(runs.delete().where(runs.c.id == key))
    return {"ok": True}


@router.get("/runs/{key}/export")
def export(key: str, fmt: Literal["json", "csv"] = "json"):
    r = get(runs, key)
    if fmt == "json":
        data = json.dumps(r, ensure_ascii=False)
        media = "application/json"
    else:
        file = io.StringIO()
        writer = csv.writer(file)
        writer.writerow(
            ["arm", "id", "split", "type", "question", "reference", "answer", "ms", "bad", *KEYS]
        )

        def safe(x):
            return "'" + x if isinstance(x, str) and x.lstrip().startswith(("=", "+", "-", "@")) else x

        for row in r["results"]:
            case = row["case"]
            writer.writerow(
                [
                    row["arm"],
                    safe(case["question_id"]),
                    case["split"],
                    case["question_type"],
                    safe(case["question"]),
                    safe(case["reference_answer"]),
                    safe((row["answer"] or {}).get("answer")),
                    row["ms"],
                    row["bad"],
                    *[row["scores"].get(k) for k in KEYS],
                ]
            )
        data = "\ufeff" + file.getvalue()
        media = "text/csv"
    return Response(
        data,
        media_type=media,
        headers={"Content-Disposition": f'attachment; filename="studypilot-{r["id"]}.{fmt}"'},
    )
