import json
from typing import Literal

from pydantic import BaseModel, Field

from app.core.config import ROOT, cfg
from app.models.db import courses, get


class Evidence(BaseModel):
    file_name: str
    page_or_section: str
    quote: str = Field(min_length=1)
    start: int | None = None
    end: int | None = None


class Case(BaseModel):
    question_id: str
    course_id: str
    question: str = Field(min_length=1, max_length=800)
    question_type: Literal["fact", "multi", "outside", "misleading", "ambiguous"]
    reference_answer: str
    expected_evidence: list[Evidence]
    expected_answerability: bool
    annotation_status: Literal["ai_generated", "human_reviewed", "human_labeled"]
    split: Literal["dev", "test"]
    accept: list[list[str]] = Field(default_factory=list)


def dataset(cid, split):
    get(courses, cid)
    path = cfg.data / "evaluation" / f"{cid}.json"
    if not path.exists() and cid == "sample":
        path = ROOT / "sample_data/questions.json"
    if not path.exists():
        return []
    data = [Case.model_validate(x) for x in json.loads(path.read_text())]
    if len({x.question_id for x in data}) != len(data) or any(x.course_id != cid for x in data):
        raise ValueError("题库课程或题号不匹配")
    return [x.model_dump() for x in data if x.split == split]


def match(anchor, h):
    if h["file_name"] != anchor["file_name"] or h["page_or_section"] != anchor["page_or_section"]:
        return False
    offset = anchor.get("start")
    if offset is None:
        return anchor["quote"] in h["text"]
    i = offset - h["start"]
    return i >= 0 and h["text"][i : i + len(anchor["quote"])] == anchor["quote"]
