import re
from statistics import mean

import numpy as np

from app.core.config import cfg
from app.evaluation.dataset import match
from app.rag.verification import support


def avg(values):
    values = [v for v in values if v is not None]
    return round(mean(values), 6) if values else None


def score(case, arm, answer, hits):
    data = {}
    anchors = case["expected_evidence"]
    if arm != "A" and anchors:
        ranks = [[i + 1 for i, h in enumerate(hits) if match(anchor, h)] for anchor in anchors]
        first = min([i for group in ranks for i in group], default=None)
        data.update(recall=avg([bool(g) for g in ranks]), mrr=1 / first if first else 0)
    if arm in ("Dense", "Hybrid"):
        return data
    truth = case["expected_answerability"]
    refused = bool(answer["refusal_reason"])
    text = answer["answer"].lower()
    gold = case.get("accept") or [[case["reference_answer"]]]
    match_key = all(any(k.lower() in text for k in group) for group in gold)
    if case["question_type"] == "misleading":
        match_key = match_key and (
            answer.get("evidence_status") == "partial"
            or bool(re.search("错误|并非|不是|不一定|不正确|不能|并不", text))
        )
    data.update(
        accuracy=int(not refused and match_key) if truth else int(refused),
        coverage=int(not refused),
        correct_refusal=int(refused) if not truth else None,
        wrong_refusal=int(refused) if truth else None,
    )
    if not refused:
        # No-context A has no evidence to judge, but can answer an out-of-scope item.
        data["unsupported_rate"] = int(not truth)
        if arm != "A":
            claims = answer["claims"]
            judgments = []
            valid = []
            supported = []
            for claim in claims:
                citations = claim["chunk_ids"]
                sentence = claim["text"].strip()

                def entailed(h):
                    if arm == "C":
                        return any(
                            c["chunk_id"] == h["chunk_id"]
                            and c["quote"] in h["text"]
                            and support(sentence, c["quote"]) == "supported"
                            for c in answer["citations"]
                        )
                    return any(
                        support(sentence, part) == "supported"
                        for part in re.split(r"(?<=[。！？])|\n", h["text"])
                    )

                judgments.append(int(any(entailed(h) for h in hits)))
                for cid in citations:
                    target = next((h for h in hits if h["chunk_id"] == cid), None)
                    valid.append(int(target is not None))
                    supported.append(int(bool(target and entailed(target))))
            data.update(faithfulness=avg(judgments), validity=avg(valid), support=avg(supported))
            data["unsupported_rate"] = int(not truth or not judgments or not all(judgments))
    return data


def usage_cost(usage):
    if not usage or any("total_tokens" not in u for _, u in usage):
        return None, None
    tokens = sum(u["total_tokens"] for _, u in usage)
    total = 0.0
    for kind, u in usage:
        if kind == "embeddings":
            if cfg.embedding_usd_per_million is None:
                return tokens, None
            total += cfg.embedding_usd_per_million * u["total_tokens"]
        else:
            if (
                cfg.input_usd_per_million is None
                or cfg.output_usd_per_million is None
                or "prompt_tokens" not in u
                or "completion_tokens" not in u
            ):
                return tokens, None
            total += (
                cfg.input_usd_per_million * u["prompt_tokens"]
                + cfg.output_usd_per_million * u["completion_tokens"]
            )
    return tokens, total / 1e6


KEYS = [
    "recall",
    "mrr",
    "accuracy",
    "faithfulness",
    "validity",
    "support",
    "unsupported_rate",
    "correct_refusal",
    "wrong_refusal",
    "coverage",
    "p50_ms",
    "p95_ms",
    "tokens",
    "cost_usd",
    "human_accuracy",
]


def aggregate(results):
    table = {}
    for arm in dict.fromkeys(r["arm"] for r in results):
        values = [r for r in results if r["arm"] == arm and not r.get("error")]
        if not values:
            continue
        metrics = {k: avg(v["scores"].get(k) for v in values) for k in KEYS}
        for p in [50, 95]:
            metrics[f"p{p}_ms"] = round(float(np.percentile([v["ms"] for v in values], p)), 2)
        metrics["n"] = len(values)
        table[arm] = metrics
    return table
