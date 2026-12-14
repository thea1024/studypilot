from app.core.config import cfg, ROOT
from app.models.db import flags, courses, rows, insert, select
from app.rag.indexing import register, process


def seed():
    if (
        not cfg.seed_demo
        or cfg.encoder == "compatible"
        or rows(select(flags).where(flags.c.id == "demo"))
    ):
        return
    c = insert(
        courses,
        id="sample",
        name="文本分析",
        description="用原创短讲义练习文本表示、分类评估和公式问答。",
        cover_color="#d99145",
        demo=1,
    )
    for f in sorted((ROOT / "sample_data").glob("*.md")):
        process(register(c["id"], f.name, "课程讲义", f.read_bytes()))
    insert(flags, id="demo")
