from datetime import datetime, timezone
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import (
    JSON,
    Column,
    ForeignKey,
    Integer,
    LargeBinary,
    MetaData,
    String,
    Table,
    UniqueConstraint,
    create_engine,
    event,
    select,
    update,
)

from app.core.config import cfg


def now():
    return datetime.now(timezone.utc).isoformat()


def uid():
    return uuid4().hex


meta = MetaData()


def col(name, kind=String, **kw):
    return Column(name, kind, **kw)


def key():
    return col("id", primary_key=True, default=uid)


def ref(name, table):
    return Column(
        name, String, ForeignKey(table + ".id", ondelete="CASCADE"), index=True, nullable=False
    )


def course():
    return ref("course_id", "courses")


def created():
    return col("created_at", default=now)


def updated():
    return col("updated_at", default=now, onupdate=now)


courses = Table(
    "courses",
    meta,
    key(),
    col("name"),
    col("description"),
    col("cover_color"),
    col("exam_date"),
    col("demo", Integer, default=0),
    created(),
    updated(),
)
docs = Table(
    "documents",
    meta,
    key(),
    course(),
    col("file_name"),
    col("source_type"),
    col("sha256"),
    col("size", Integer),
    col("status"),
    col("error"),
    col("warnings", JSON, default=list),
    col("version", Integer, default=1),
    col("chunks", Integer, default=0),
    col("locations", Integer, default=0),
    col("model"),
    created(),
    updated(),
    UniqueConstraint("course_id", "sha256"),
)
files = Table(
    "files",
    meta,
    ref("document_id", "documents"),
    col("content", LargeBinary),
    col("units", JSON),
    UniqueConstraint("document_id"),
)
chunks = Table(
    "chunks",
    meta,
    key(),
    course(),
    ref("document_id", "documents"),
    col("document_version", Integer),
    col("file_name"),
    col("source_type"),
    col("page_or_section"),
    col("page", Integer),
    col("method"),
    col("raw_text"),
    col("text"),
    col("start", Integer),
    col("token_count", Integer),
    col("index_version", index=True),
    col("model"),
    col("vector", LargeBinary),
    col("terms", JSON),
)
threads = Table("threads", meta, key(), course(), col("title"), created(), updated())
turns = Table(
    "turns",
    meta,
    key(),
    course(),
    ref("thread_id", "threads"),
    col("question"),
    col("result", JSON),
    col("feedback", Integer, default=0),
    created(),
)
traces = Table("traces", meta, key(), course(), ref("turn_id", "turns"), col("stages", JSON), created())
stars = Table(
    "stars",
    meta,
    key(),
    course(),
    ref("turn_id", "turns"),
    col("chunk_id", default=""),
    col("mastered", Integer, default=0),
    created(),
    UniqueConstraint("turn_id", "chunk_id"),
)
runs = Table(
    "runs",
    meta,
    key(),
    course(),
    col("status"),
    col("config", JSON),
    col("results", JSON, default=list),
    col("metrics", JSON, default=dict),
    col("error"),
    col("done", Integer, default=0),
    col("total", Integer),
    created(),
    updated(),
)
flags = Table("flags", meta, key())
cfg.data.mkdir(parents=True, exist_ok=True)
engine = create_engine(
    "sqlite:///" + str(cfg.data / "study.sqlite3"),
    connect_args={"check_same_thread": False, "timeout": 30},
)


@event.listens_for(engine, "connect")
def configure(conn, _):
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA secure_delete=ON")


def rows(stmt):
    with engine.connect() as db:
        return [dict(row) for row in db.execute(stmt).mappings()]


def get(table, id):
    result = rows(select(table).where(table.c.id == id))
    if not result:
        raise HTTPException(404, "记录不存在或已删除")
    return result[0]


def insert(table, **values):
    with engine.begin() as db:
        return dict(db.execute(table.insert().values(**values).returning(table)).mappings().one())


def change(table, id, **values):
    with engine.begin() as db:
        db.execute(update(table).where(table.c.id == id).values(**values))


def init():
    meta.create_all(engine)
    with engine.begin() as db:
        db.execute(
            docs.update()
            .where(docs.c.status.notin_(["ready", "failed"]))
            .values(status="failed", error="上次处理被中断，请重新解析")
        )
        db.execute(
            runs.update().where(runs.c.status == "running").values(status="failed", error="上次任务中断")
        )
