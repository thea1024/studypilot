import hashlib
from pathlib import Path
from threading import RLock

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.core.config import MAX_BYTES
from app.models.db import change, chunks, courses, docs, engine, files, get, now, rows, uid
from app.providers.compatible import ProviderError
from app.rag.chunking import split
from app.rag.embedding import encode, identity
from app.rag.parsers import parse

lock = RLock()
PROD = "prod:512:64:v1"


def version(size, overlap):
    return PROD if (size, overlap) == (512, 64) else f"exp:{size}:{overlap}:v1"


def register(cid, name, source, raw):
    get(courses, cid)
    if not 0 < len(raw) <= MAX_BYTES:
        raise HTTPException(413, "文件为空或超过 32 MB")
    name = Path(name).name
    if (
        len(name) > 200
        or any(ord(ch) < 32 for ch in name)
        or Path(name).suffix.lower() not in (".pdf", ".pptx", ".docx", ".txt", ".md", ".markdown")
    ):
        raise HTTPException(415, "请上传 PDF、PPTX、DOCX、TXT 或 Markdown，文件名限 200 字")
    key = uid()
    try:
        with engine.begin() as db:
            db.execute(
                docs.insert().values(
                    id=key,
                    course_id=cid,
                    file_name=name,
                    source_type=source,
                    sha256=hashlib.sha256(raw).hexdigest(),
                    size=len(raw),
                    status="pending",
                )
            )
            db.execute(files.insert().values(document_id=key, content=raw))
    except IntegrityError:
        raise HTTPException(409, "本课程中已存在相同文件") from None
    return key


def build(doc, units, size=512, overlap=64):
    ver = version(size, overlap)
    values = []
    for part in split(units, size, overlap):
        part.pop("raw_text")  # raw units stay in files once, not duplicated per overlapping chunk
        values.append(
            dict(
                part,
                id=uid(),
                document_version=doc["version"],
                document_id=doc["id"],
                course_id=doc["course_id"],
                source_type=doc["source_type"],
                file_name=doc["file_name"],
                index_version=ver,
                model=identity(),
            )
        )
        if len(values) > 5000:
            raise ValueError("切片数超过 5000，请拆分文件")
    if not values:
        raise ValueError("未识别到可检索文本，请先做 OCR 或上传文字版")
    if ver == PROD:
        change(docs, doc["id"], status="embedding")
    for i in range(0, len(values), 24):
        group = values[i : i + 24]
        vectors, _ = encode([item["text"] for item in group])
        for item, v in zip(group, vectors):
            item["vector"] = v.tobytes()
    with engine.begin() as db:
        db.execute(
            chunks.delete().where(chunks.c.document_id == doc["id"], chunks.c.index_version == ver)
        )
        db.execute(chunks.insert(), values)
        if ver == PROD:
            db.execute(
                docs.update()
                .where(docs.c.id == doc["id"])
                .values(status="ready", chunks=len(values), model=identity())
            )
            db.execute(courses.update().where(courses.c.id == doc["course_id"]).values(updated_at=now()))


def process(key, parsed=None):
    with lock:
        try:
            doc = get(docs, key)
            change(docs, key, status="parsing", error=None)
            if parsed is None:
                raw = rows(select(files.c.content).where(files.c.document_id == key))[0]["content"]
                parsed = parse(raw, Path(doc["file_name"]).suffix.lower()[1:])
            units, warnings = parsed
            with engine.begin() as db:
                db.execute(files.update().where(files.c.document_id == key).values(units=units))
            change(docs, key, status="chunking", locations=len(units), warnings=warnings)
            build(doc, units)
        except Exception as e:
            change(
                docs,
                key,
                status="failed",
                error=str(e)[:180]
                if isinstance(e, (ValueError, ProviderError))
                else "处理失败，请检查文件与模型后重试",
            )


def ensure(cid, config):
    ver = version(config.size, config.overlap)
    with lock:
        ready = rows(select(docs).where(docs.c.course_id == cid, docs.c.status == "ready"))
        if any(d["model"] != identity() for d in ready):
            raise HTTPException(409, "向量模型已变化，请在课程详情重新解析全部旧资料")
        if ver != PROD:
            existing = {
                r["document_id"]
                for r in rows(
                    select(chunks.c.document_id)
                    .where(chunks.c.course_id == cid, chunks.c.index_version == ver)
                    .distinct()
                )
            }
            for doc in ready:
                if doc["id"] not in existing:
                    units = rows(select(files.c.units).where(files.c.document_id == doc["id"]))[0][
                        "units"
                    ]
                    build(doc, units, config.size, config.overlap)
    return ver
