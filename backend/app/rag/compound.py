"""Two independently supported subquestions, sharing the same total context budget."""

import re

from app.rag.retrieval import keywords, retrieve
from app.rag.verification import INJECTION, assess


def decompose(question):
    if INJECTION.search(question) or re.search(r"假设|既然|如果|是否|一定|不一定|只能|所有", question):
        return []
    text = re.sub(r"^(?:请|分别|对比|比较|简述|结合.{0,5}说明|解释|同时|说明)+", "", question.strip())
    parts = re.split(r"[；;]|[？?]\s*(?=\S)|[，,]\s*(?:同时|以及|还要|并且|分别)?", text, maxsplit=1)
    if len(parts) != 2:
        if re.search(r"(?<![A-Za-z])[A-Za-z]\s*[和与]\s*[A-Za-z](?![A-Za-z])", text):
            return []
        parts = re.split(r"以及|和|与", text, maxsplit=1)
    if len(parts) != 2:
        return []
    parts = [re.sub(r"^(?:同时|说明|再|分别|解释|请|并)+", "", p.strip()).strip("？? ") for p in parts]
    if min(map(len, parts)) < 3 or any(
        re.match(r"^(?:它|这|那|其|该|怎么|为什么|如何)", p) for p in parts
    ):
        return []
    left, right = (set(keywords(p)) for p in parts)
    if not left - right or not right - left:
        return []
    return parts


def compound_context(cid, parts, config, trace):
    trials = [retrieve(cid, part, config, trace) for part in parts]
    # Interleave unique chunks, with no extra context beyond top_k.
    hits = []
    seen = set()
    for pair in zip(*(trial["hits"] for trial in trials), strict=False):
        for hit in pair:
            if hit["chunk_id"] not in seen:
                seen.add(hit["chunk_id"])
                hits.append(dict(hit, rank=len(hits) + 1))
    for trial in trials:
        for hit in trial["hits"]:
            if hit["chunk_id"] not in seen:
                seen.add(hit["chunk_id"])
                hits.append(dict(hit, rank=len(hits) + 1))
    hits = hits[: config.top_k]
    with trace.step("分项证据评估", parts, dict(top_k=config.top_k, threshold=config.threshold)) as step:
        checks = []
        for part, trial in zip(parts, trials):
            own = [h for h in trial["hits"] if any(h["chunk_id"] == x["chunk_id"] for x in hits)]
            checks.append(assess(part, own, config.threshold))
        step["output"] = dict(checks=checks, selected=[h["chunk_id"] for h in hits])
    return hits, checks


def compose(parts, answers, mode, model):
    def collect(k):
        return [v for a in answers for v in a[k]]

    claims = collect("claims")
    conflicts = any(a["evidence_status"] == "conflicting" for a in answers)
    missing = [q for q, a in zip(parts, answers) if not a["claims"]]
    status = (
        "conflicting"
        if conflicts
        else "insufficient"
        if not claims
        else "sufficient"
        if all(a["evidence_status"] == "sufficient" for a in answers)
        else "partial"
    )
    error = next((a["error"] for a in answers if a["error"]), None)
    text = "\n\n".join(f"**第 {i} 项**\n\n" + a["answer"] for i, a in enumerate(answers, 1))
    return dict(
        answer=text,
        mode=mode,
        evidence_status=status,
        claims=claims,
        citations=collect("citations"),
        grounded_sections=collect("grounded_sections"),
        derived_sections=collect("derived_sections"),
        external_knowledge_sections=collect("external_knowledge_sections"),
        unanswered_parts=missing,
        refusal_reason=None if claims else "各部分均缺少可确认的证据",
        verification_status="incomplete" if error else "checked",
        error=error,
        model=model or "本地原文摘录",
    )
