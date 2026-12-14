from time import perf_counter
from app.rag.retrieval import retrieve, rewrite
from app.rag.verification import assess
from app.rag.generation import finish
from app.schemas.inputs import Config
from app.core.config import cfg
from app.telemetry.trace import Trace


def pipeline(cid, question, mode="strict", history=None, model=None, config=None, trace=None):
    trace = trace or Trace()
    config = config or Config()
    start = perf_counter()
    with trace.step("问题改写", dict(original=question, history=history or [])) as s:
        query = rewrite(question, history or [])
        s["output"] = query
    result = retrieve(cid, query, config, trace)
    with trace.step(
        "证据评估", [h["chunk_id"] for h in result["hits"]], dict(threshold=config.threshold)
    ) as s:
        ev = assess(query, result["hits"], config.threshold)
        s["output"] = ev
    tick = perf_counter()
    if model is None:
        model = cfg.llm_model if cfg.llm_provider == "compatible" else ""
    answer = finish(cid, query, result["hits"], ev, mode, trace, model)
    answer.update(
        query=query,
        retrieval_ms=result["ms"],
        generation_ms=round((perf_counter() - tick) * 1000, 2),
        total_ms=round((perf_counter() - start) * 1000, 2),
    )
    with trace.step("结构化答案", dict(mode=mode)) as s:
        s["output"] = answer
    return answer, trace, result["hits"]
