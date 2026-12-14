import json
import re

from app.core.config import ROOT
from app.providers.compatible import ProviderError, complete
from app.rag.verification import INJECTION, check_citation, support


def prompt(name):
    return (ROOT / "prompts" / (name + ".txt")).read_text()


def choose(choices, q, trace, model):
    data = dict(question=q, evidence=[dict(id=n, text=c["quote"]) for n, c in enumerate(choices, 1)])
    with trace.step("组装上下文", q, dict(prompt="grounded.txt")) as s:
        s["output"] = data
    with trace.step(
        "依据原文生成", data, dict(temperature=0, max_tokens=72), model or "本地原文摘录", not choices
    ) as s:
        if not choices:
            return []
        if not model:
            ids = [i + 1 for i, c in enumerate(choices) if c["score"] >= choices[0]["score"] - 0.13][:3]
        else:
            reply, s["usage"] = complete(
                prompt("grounded"), json.dumps(data, ensure_ascii=False), model, 72
            )
            try:
                ids = json.loads(re.search(r"\{.*\}", reply, re.S)[0])["selected"]
                if not isinstance(ids, list) or any(
                    type(x) is not int or not 1 <= x <= len(choices) for x in ids
                ):
                    raise ValueError
            except (ValueError, TypeError, KeyError):
                s["status"] = "repaired"
                s["error"] = "输出不符合编号约束，回退到排名最高的原句"
                ids = [1]
        s["output"] = list(dict.fromkeys(ids))[:3]
        picked = [choices[i - 1] for i in s["output"]]
        # Single-topic answers should not pad a precise quote with weaker passages.
        if picked and not re.search("和|及|与|对比|比较|分别|同时|、|哪些", q):
            cutoff = max(item["score"] for item in picked) - 0.20
            picked = [item for item in picked if item["score"] >= cutoff]
        return [
            x
            for i, x in enumerate(picked)
            if not any(i != j and x["quote"] in y["quote"] for j, y in enumerate(picked))
        ]


def derive(citations, q):
    if not re.search("比例|占比|百分|比重", q):
        return []
    for c in citations:
        m = re.search(r"总成绩\((\d+)\)\s*=\s*平时成绩\((\d+)\)\s*\+\s*期末考试\((\d+)\)", c["quote"])
        if m:
            total, usual, exam = map(int, m.groups())
            if total == usual + exam and total:
                expr = f"{exam}/{total} = {100 * exam / total:g}\\%"
                return [
                    dict(
                        text="根据总成绩的构成，期末考试占比为 $"
                        + expr
                        + f"$，平时成绩占比为 {100 * usual / total:g}%。",
                        chunk_ids=[c["chunk_id"]],
                        rule="sum_and_ratio",
                    )
                ]
    return []


def finish(cid, q, hits, ev, mode, trace, model):
    status = ev["status"]
    choices = [] if status in ("insufficient", "conflicting") else ev["choices"]
    failed = None
    try:
        selected = choose(choices, q, trace, model)
    except ProviderError as exc:
        failed = str(exc)
        selected = []
    claims = []
    cites = []
    with trace.step("引用校验", selected) as s:
        checked = [check_citation(cid, hits, x) for x in selected]
        s["output"] = [{"id": x["chunk_id"], "valid": bool(c)} for x, c in zip(selected, checked)]
    with trace.step("事实一致性", [x["quote"] for x in selected], {"max_repairs": 1}) as s:
        checks = []
        for x, c in zip(selected, checked):
            text = x.get("claim", x["quote"])
            verdict = support(text, c["quote"]) if c else "unsupported"
            checks.append(dict(claim=text, verdict=verdict, chunk_id=x["chunk_id"]))
            if verdict == "supported":
                cites.append(c)
                claims.append(dict(text=text, chunk_ids=[c["chunk_id"]], verdict=verdict))
        s["output"] = checks
        if len(cites) != len(selected):
            status = "partial"
    if not cites and status != "conflicting":
        status = "insufficient"
    refusal = ev.get("clarification") or {
        "insufficient": "现有课程资料没有提供足够证据。可以换个关键词，或补充相关讲义。",
        "conflicting": "资料对同一事实给出了不同说法，请核对原文后再下结论。",
    }.get(status)
    if status == "conflicting":
        for item in ev["choices"]:
            if any(k in item["quote"] for k in ev["conflicts"]):
                c = check_citation(cid, hits, item)
                if c:
                    cites.append(c)
            if len(cites) >= 4:
                break
    external = []
    with trace.step(
        "模型知识拓展",
        q,
        dict(prompt="expand.txt"),
        model,
        mode != "expand"
        or not model
        or bool(failed)
        or bool(INJECTION.search(q))
        or bool(ev.get("clarification")),
    ) as s:
        if s["status"] != "skipped":
            try:
                text, s["usage"] = complete(
                    prompt("expand"),
                    json.dumps(
                        {"question": q, "extracts": [c["text"] for c in claims]}, ensure_ascii=False
                    ),
                    model,
                    180,
                )
                if not re.search(
                    r"\[\d+\]|第\s*\d+\s*页|\.pdf|https?://|课程资料显示", text, re.I
                ) and not INJECTION.search(text):
                    external = [text]
                s["output"] = external
            except ProviderError as exc:
                failed = str(exc)
                s.update(status="error", error=failed)
    derived = derive(cites, q) if claims else []
    unanswered = [q] if refusal else ev["missing"] if status == "partial" else []
    grounded = [c["text"] for c in claims]
    parts = grounded.copy()
    if failed and not claims:
        refusal = "模型校验未完成，请重试。"
    if refusal:
        parts.append(refusal)
    if status == "partial":
        parts.append("以上仅为相关原文，资料未能证实问题的全部前提或细节。")
    if derived:
        parts.append("**基于资料的推导**\n\n" + "\n".join(d["text"] for d in derived))
    if external:
        parts.append("**模型补充，未经课程资料验证**\n\n" + "\n".join(external))
    if mode == "expand" and not model:
        parts.append("当前为本地摘录模式，启用生成模型后可查看知识拓展。")
    return dict(
        answer="\n\n".join(parts),
        mode=mode,
        evidence_status=status,
        claims=claims,
        citations=cites,
        grounded_sections=grounded,
        derived_sections=derived,
        external_knowledge_sections=external,
        unanswered_parts=unanswered,
        refusal_reason=refusal,
        verification_status="incomplete" if failed else "checked",
        error=failed,
        model=model or "本地原文摘录",
    )
