import re
from time import perf_counter

import numpy as np
from fastapi import HTTPException
from rank_bm25 import BM25Plus

from app.models.db import chunks, courses, docs, get, rows, select
from app.rag.chunking import clean, terms
from app.rag.embedding import encode, identity
from app.rag.indexing import ensure

STOP = set(
    "什么 的 了 呢 是 有 与 和 及 哪些 如何 可以 介绍 解释 请 请问 为何 区别 一个 中 为什么 怎样 哪个 这 在 有什么 我 讲义 分别 课程 课件 中的 多少 什么是 怎么 主要 简述 作用 定义 吗 它 这个 他们 其 具体".split()
)


def keywords(q):
    words = terms(clean(q))
    return list(
        dict.fromkeys(
            t for t in words if t not in STOP and (len(t) > 1 or t.isascii() or t in "熵门核域")
        )
    )


def rewrite(q, history):
    if history and re.search(
        r"^(?:那|它|这|他|前者|后者|还有|其|为什么呢|如何计算|举个|再|能否|有何|怎么|有什么|如何理解|优缺点|举例)",
        q,
    ):
        prev = next((x for x in history[::-1] if not re.match("^(那|它|这|其|还有|再)", x)), history[-1])
        return prev[:300] + " " + q
    return q


def corpus(cid, ver):
    return rows(
        select(chunks)
        .join(docs, chunks.c.document_id == docs.c.id)
        .where(
            chunks.c.course_id == cid,
            docs.c.course_id == cid,
            docs.c.status == "ready",
            docs.c.version == chunks.c.document_version,
            chunks.c.index_version == ver,
        )
        .order_by(chunks.c.file_name, chunks.c.page, chunks.c.start, chunks.c.id)
    )


def public(item):
    return dict(
        chunk_id=item["id"],
        **{k: v for k, v in item.items() if k not in ("id", "vector", "terms", "raw_text")},
    )


def retrieve(cid, q, config, trace):
    start = perf_counter()
    get(courses, cid)
    with trace.step("选择索引", cid, config.model_dump(), identity()) as s:
        ver = ensure(cid, config)
        items = corpus(cid, ver)
        s["output"] = dict(version=ver, chunks=len(items))
    ids = list(range(len(items)))

    def rank(scores, positive=False):
        return sorted([i for i in ids if not positive or scores[i] > 0], key=lambda i: -scores[i])[
            : config.candidates
        ]

    def view(order, scores):
        return [
            dict(**public(items[i]), rank=n, score=round(float(scores[i]), 7))
            for n, i in enumerate(order, 1)
        ]

    dense = []
    sparse = []
    use_dense = config.strategy != "bm25" and bool(items)
    with trace.step("查询向量", q, model=identity(), skip=not use_dense) as s:
        if use_dense:
            vector, usage = encode([q])
            s["usage"] = usage
            s["output"] = dict(dimensions=vector.shape[1], sample=vector[0, :10].round(5).tolist())
    with trace.step("Dense 召回", q, dict(limit=config.candidates), identity(), not use_dense) as s:
        if use_dense:
            if any(d["model"] != identity() or len(d["vector"]) != 4 * vector.shape[1] for d in items):
                raise HTTPException(409, "模型或维度不一致，请重建课程索引")
            sims = np.stack([np.frombuffer(d["vector"], dtype=np.float32) for d in items]) @ vector[0]
            dense = rank(sims)
            s["output"] = view(dense, sims)
    words = keywords(q) or terms(q)
    use_sparse = config.strategy != "dense" and bool(items) and any(x["terms"] for x in items)
    with trace.step(
        "BM25 召回", words, dict(limit=config.candidates, k1=1.5, b=0.75, delta=0), skip=not use_sparse
    ) as s:
        if use_sparse:
            bm = BM25Plus([x["terms"] for x in items], delta=0).get_scores(words)
            sparse = rank(bm, True)
            s["output"] = view(sparse, bm)
    hybrid = config.strategy == "hybrid"
    with trace.step(
        "RRF 融合",
        [[items[i]["id"] for i in route] for route in (dense, sparse)],
        {"k": 60},
        skip=not hybrid,
    ) as s:
        if hybrid:
            scores = {}
            for route in (dense, sparse):
                for n, i in enumerate(route, 1):
                    scores[i] = scores.get(i, 0) + 1 / (60 + n)
            order = sorted(scores, key=lambda i: -scores[i])
            s["output"] = view(order, scores)
        elif config.strategy == "dense":
            order, scores = dense, sims if dense else {}
        else:
            order, scores = sparse, bm if sparse else {}
    with trace.step(
        "候选重排",
        [items[i]["id"] for i in order],
        model="关键词覆盖率 + 倒数排名",
        skip=not config.rerank,
    ) as s:
        if config.rerank:
            scores = {
                i: sum(w in items[i]["text"].lower() for w in words) / max(1, len(words)) + 0.25 / n
                for n, i in enumerate(order, 1)
            }
            order = sorted(scores, key=lambda i: -scores[i])
            s["output"] = view(order, scores)
    hits = view(order[: config.top_k], scores)
    return dict(
        hits=hits,
        ms=round((perf_counter() - start) * 1000, 2),
        tokens=sum(x["token_count"] for x in hits),
        index_version=ver,
    )
