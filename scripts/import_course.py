"""Import explicitly selected local course materials. Do not use a remote encoder."""

import argparse
import hashlib
import json
from pathlib import Path

from app.core.config import ROOT, cfg
from app.models.db import courses, docs, get, init, insert, rows, select
from app.rag.indexing import process, register
from fastapi import HTTPException


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    parser.add_argument("name")
    parser.add_argument("--description", default="")
    parser.add_argument("--color", default="#7660cd")
    parser.add_argument("--reuse-local-parse", action="store_true")
    args = parser.parse_args()
    if cfg.encoder == "compatible":
        raise RuntimeError("本工具仅使用本地向量模型")
    init()
    matched = rows(select(courses).where(courses.c.name == args.name))
    course = (
        matched[0]
        if matched
        else insert(
            courses,
            name=args.name,
            description=args.description,
            cover_color=args.color,
        )
    )
    for path in sorted(args.folder.iterdir(), reverse=True):
        if path.suffix.lower() not in (".pdf", ".docx", ".pptx", ".md", ".txt"):
            continue
        raw = path.read_bytes()
        try:
            key = register(course["id"], path.name, "课程讲义", raw)
        except HTTPException as ex:
            if ex.status_code == 409:
                continue
            raise
        cache = ROOT / "tmp" / (hashlib.sha256(raw).hexdigest() + ".parsed")
        process(
            key,
            json.loads(cache.read_text())
            if args.reuse_local_parse and cache.exists()
            else None,
        )
        doc = get(docs, key)
        print(
            course["name"],
            path.name,
            doc["status"],
            doc["locations"],
            doc["chunks"],
            doc["error"],
            flush=True,
        )


if __name__ == "__main__":
    main()
