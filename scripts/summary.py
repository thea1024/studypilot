"""Strip the per-question text and documents before saving a local metrics summary."""

import json

from app.models.db import rows, runs, select


def summarize(row):
    config = row["config"]
    arms = {}
    for arm, metrics in row["metrics"].items():
        values = [v for v in row["results"] if v["arm"] == arm]
        categories = {}
        for v in values:
            key = v["case"]["question_type"]
            counts = categories.setdefault(key, {"n": 0, "passed": 0})
            counts["n"] += 1
            if v["scores"].get("accuracy"):
                counts["passed"] += 1
        arms[arm] = {
            "metrics": metrics,
            "groups": categories,
            "denominators": {
                k: sum(v["scores"].get(k) is not None for v in values)
                for k in metrics
                if k not in ("p50_ms", "p95_ms", "n")
            },
        }
    return {
        "run": row["id"][:8],
        "version": config.get("pipeline_version", "1.0"),
        "split": config["split"],
        "kind": config["kind"],
        "cases": config["count"],
        "encoder": config["encoder"],
        "model": config["model"],
        "retrieval": config["retrieval"],
        "requests": config.get("actual_calls"),
        "data_hash": config["dataset_sha256"],
        "code_hash": config.get("pipeline_sha256"),
        "arms": arms,
    }


if __name__ == "__main__":
    jobs = rows(
        select(runs).where(runs.c.status == "completed").order_by(runs.c.created_at)
    )
    print(json.dumps([summarize(r) for r in jobs], ensure_ascii=False, indent=2))
