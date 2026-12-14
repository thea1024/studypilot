"""Run an offline development or test benchmark. Refuse external services."""

import argparse

from app.api.evaluation import Plan, gate, resolve, run
from app.core.config import cfg
from app.models.db import courses, get, insert, rows, runs, select


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("course")
    parser.add_argument("split", choices=["dev", "test"])
    parser.add_argument("kind", choices=["ablation", "compare", "enhanced"])
    parser.add_argument("--limit", type=int, default=50)
    parser.add_argument("--threshold", type=float, default=0.35)
    args = parser.parse_args()
    cid = rows(select(courses.c.id).where(courses.c.name == args.course))[0]["id"]
    cases, conf = resolve(
        Plan(
            course_id=cid,
            split=args.split,
            kind=args.kind,
            budget=cfg.eval_max_requests,
            limit=args.limit,
            threshold=args.threshold,
        )
    )
    if (
        not cases
        or conf["external"]
        or conf["upper"] > cfg.eval_max_requests
        or (not conf["model"] and args.kind == "compare")
    ):
        raise SystemExit("Check local models, dataset and request budget")
    print("Local only, maximum requests", conf["upper"], flush=True)
    gate.acquire()
    job = insert(
        runs,
        course_id=cid,
        status="running",
        config=conf,
        total=len(cases) * len(conf["arms"]),
    )
    run(job["id"], cases)
    result = get(runs, job["id"])
    print(
        result["status"], result["done"], result["error"], result["metrics"], flush=True
    )
    if result["status"] != "completed":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
