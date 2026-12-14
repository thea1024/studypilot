from urllib.parse import quote

from fastapi import APIRouter, BackgroundTasks, Form, HTTPException, Response, UploadFile
from sqlalchemy import func, select

from app.core.config import MAX_BYTES, cfg
from app.models.db import (
    change,
    chunks,
    courses,
    docs,
    engine,
    files,
    get,
    insert,
    now,
    rows,
    runs,
    stars,
    threads,
    traces,
    turns,
)
from app.providers.compatible import remote
from app.rag.embedding import identity
from app.rag.indexing import lock, process, register
from app.schemas.inputs import Course, Sources

router = APIRouter()


def counts(table):
    return (
        select(func.count())
        .select_from(table)
        .where(table.c.course_id == courses.c.id)
        .correlate(courses)
        .scalar_subquery()
    )


@router.get("/home")
def home():
    listing = rows(
        select(
            courses,
            counts(docs).label("documents"),
            counts(turns).label("turns"),
            counts(stars).label("stars"),
        ).order_by(courses.c.demo, courses.c.updated_at.desc())
    )
    recent = rows(
        select(turns.c.id, turns.c.course_id, turns.c.thread_id, turns.c.created_at, turns.c.question)
        .order_by(turns.c.created_at.desc())
        .limit(8)
    )
    external = (cfg.llm_provider == "compatible" and remote(cfg.llm_base_url)) or (
        cfg.encoder == "compatible" and remote(cfg.embedding_base_url)
    )
    return dict(
        courses=listing,
        recent=recent,
        model=cfg.llm_model if cfg.llm_provider == "compatible" else "本地原文摘录",
        encoder=identity(),
        external=external,
        provider=cfg.llm_provider,
    )


@router.post("/courses")
def create(req: Course):
    return insert(courses, **req.model_dump(mode="json"))


@router.put("/courses/{cid}")
def edit(cid: str, req: Course):
    get(courses, cid)
    change(courses, cid, **req.model_dump(mode="json"))
    return get(courses, cid)


@router.delete("/courses/{cid}")
def remove_course(cid: str):
    with lock, engine.begin() as db:
        db.execute(courses.delete().where(courses.c.id == cid))
    return {"ok": True}


@router.get("/courses/{cid}/documents")
def listing(cid: str):
    get(courses, cid)
    return rows(select(docs).where(docs.c.course_id == cid).order_by(docs.c.file_name))


@router.post("/courses/{cid}/documents")
async def upload(
    cid: str, file: UploadFile, tasks: BackgroundTasks, source_type: Sources = Form("课程讲义")
):
    raw = await file.read(MAX_BYTES + 1)
    key = register(cid, file.filename or "", source_type, raw)
    tasks.add_task(process, key)
    return get(docs, key)


@router.get("/documents/{key}")
def parsed(key: str):
    return dict(
        **get(docs, key),
        units=rows(select(files.c.units).where(files.c.document_id == key))[0]["units"] or [],
    )


@router.get("/documents/{key}/original")
def original(key: str):
    doc = get(docs, key)
    pdf = doc["file_name"].lower().endswith(".pdf")
    name = quote(doc["file_name"])
    return Response(
        rows(select(files.c.content).where(files.c.document_id == key))[0]["content"],
        media_type="application/pdf" if pdf else "application/octet-stream",
        headers={
            "Content-Disposition": ("inline" if pdf else "attachment") + f"; filename*=UTF-8''{name}",
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "no-store",
        },
    )


@router.post("/documents/{key}/retry")
def retry(key: str, tasks: BackgroundTasks):
    with lock, engine.begin() as db:
        d = get(docs, key)
        if d["status"] not in ("ready", "failed"):
            raise HTTPException(409, "文件正在处理")
        db.execute(chunks.delete().where(chunks.c.document_id == key))
        db.execute(
            docs.update()
            .where(docs.c.id == key)
            .values(version=d["version"] + 1, status="pending", chunks=0, error=None)
        )
    tasks.add_task(process, key)
    return {"ok": True}


@router.delete("/documents/{key}")
def remove_doc(key: str):
    with lock, engine.begin() as db:
        cid = get(docs, key)["course_id"]
        db.execute(docs.delete().where(docs.c.id == key))
        db.execute(courses.update().where(courses.c.id == cid).values(updated_at=now()))
        # Remove traces containing retrieved material even if the final answer did not cite it.
        for record in list(db.execute(select(traces).where(traces.c.course_id == cid)).mappings()):
            if key in str(record["stages"]):
                db.execute(turns.delete().where(turns.c.id == record["turn_id"]))
        db.execute(
            threads.delete().where(
                threads.c.course_id == cid, ~threads.c.id.in_(select(turns.c.thread_id))
            )
        )
        db.execute(runs.delete().where(runs.c.course_id == cid))
    return {"ok": True}
