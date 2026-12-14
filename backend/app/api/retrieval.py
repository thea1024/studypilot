from fastapi import APIRouter
from app.schemas.inputs import Search
from app.rag.retrieval import retrieve
from app.telemetry.trace import Trace

router = APIRouter()


@router.post("/v1/retrieve")
def search(req: Search):
    trace = Trace()
    result = retrieve(req.course_id, req.question, req.config, trace)
    return dict(**result, stages=trace.stages)
