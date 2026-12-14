from fastapi import APIRouter
from app.schemas.inputs import Search
from app.rag.retrieval import retrieve
from app.telemetry.trace import Trace

router = APIRouter()


@router.post("/v1/retrieve")
def search(req: Search):
    trace = Trace()
    result = retrieve(req.course_id, req.question, req.config, trace)
    from app.rag.verification import assess

    ev = assess(req.question, result["hits"], req.config.threshold)
    return dict(**result, assessment=ev, stages=trace.stages)


@router.get("/courses/{cid}/traces")
def history(cid: str):
    from app.models.db import traces, turns, rows, select

    return rows(
        select(traces.c.id, traces.c.created_at, turns.c.question)
        .join(turns)
        .where(traces.c.course_id == cid)
        .order_by(traces.c.created_at.desc())
        .limit(100)
    )


@router.get("/traces/{key}")
def trace(key: str):
    from app.models.db import traces, get

    return get(traces, key)
