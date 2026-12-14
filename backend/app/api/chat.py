from typing import Literal
from fastapi import APIRouter, HTTPException
from sqlalchemy.exc import IntegrityError
from app.models.db import (
    rows,
    get,
    insert,
    change,
    select,
    engine,
    threads,
    turns,
    traces,
    stars,
    uid,
    now,
    chunks,
)
from app.rag.pipeline import pipeline
from app.schemas.inputs import Ask

router = APIRouter()


@router.post("/v1/ask")
def ask(req: Ask):
    tid = req.thread_id or uid()
    history = []
    if req.thread_id:
        if get(threads, tid)["course_id"] != req.course_id:
            raise HTTPException(409, "对话与课程不匹配")
        history = [
            r["question"]
            for r in rows(
                select(turns.c.question)
                .where(turns.c.thread_id == tid)
                .order_by(turns.c.created_at.desc())
                .limit(4)
            )
        ][::-1]
    answer, trace, hits = pipeline(req.course_id, req.question, req.mode, history)
    turn_id = uid()
    answer["trace_id"] = uid()
    try:
        with engine.begin() as db:
            if not req.thread_id:
                db.execute(
                    threads.insert().values(id=tid, course_id=req.course_id, title=req.question[:48])
                )
            else:
                db.execute(threads.update().where(threads.c.id == tid).values(updated_at=now()))
            if hits:
                active = set(
                    db.scalars(select(chunks.c.id).where(chunks.c.id.in_([h["chunk_id"] for h in hits])))
                )
                if len(active) != len(hits):
                    raise HTTPException(409, "资料刚刚发生变化，请重试")
            db.execute(
                turns.insert().values(
                    id=turn_id,
                    course_id=req.course_id,
                    thread_id=tid,
                    question=req.question,
                    result=answer,
                )
            )
            db.execute(
                traces.insert().values(
                    id=answer["trace_id"], course_id=req.course_id, turn_id=turn_id, stages=trace.stages
                )
            )
    except IntegrityError:
        raise HTTPException(409, "课程或对话已删除") from None
    return get(turns, turn_id)


@router.get("/courses/{cid}/threads")
def conversations(cid: str):
    return rows(select(threads).where(threads.c.course_id == cid).order_by(threads.c.updated_at.desc()))


@router.get("/threads/{tid}")
def history(tid: str):
    get(threads, tid)
    return rows(select(turns).where(turns.c.thread_id == tid).order_by(turns.c.created_at))


@router.delete("/threads/{tid}")
def delete_thread(tid: str):
    with engine.begin() as db:
        db.execute(threads.delete().where(threads.c.id == tid))
    return {"ok": True}


@router.put("/turns/{key}/feedback")
def feedback(key: str, value: int):
    if value not in (-1, 0, 1):
        raise HTTPException(422, "请提交有效反馈")
    change(turns, key, feedback=value)
    return get(turns, key)


@router.get("/stars")
def favorites():
    return rows(
        select(stars, turns.c.question, turns.c.result, turns.c.thread_id)
        .join(turns)
        .order_by(stars.c.created_at.desc())
    )


@router.post("/stars/{turn_id}")
def star(turn_id: str, chunk_id: str = ""):
    turn = get(turns, turn_id)
    if chunk_id and not any(c["chunk_id"] == chunk_id for c in turn["result"]["citations"]):
        raise HTTPException(400, "引用不存在")
    try:
        return insert(stars, course_id=turn["course_id"], turn_id=turn_id, chunk_id=chunk_id)
    except IntegrityError:
        raise HTTPException(409, "已收藏") from None


@router.put("/stars/{key}")
def mark(key: str, mastered: bool):
    change(stars, key, mastered=int(mastered))
    return get(stars, key)


@router.delete("/stars/{key}")
def unstar(key: str):
    with engine.begin() as db:
        db.execute(stars.delete().where(stars.c.id == key))
    return {"ok": True}
