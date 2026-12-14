from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Course(Input):
    name: str = Field(min_length=1, max_length=64)
    description: str = Field("", max_length=400)
    exam_date: date | None = None
    cover_color: str = Field("#7761d9", pattern=r"^#[a-fA-F0-9]{6}$")


Sources = Literal["教材", "课程讲义", "课堂笔记", "平时作业", "往年试卷", "考试范围", "其他资料"]


class Query(Input):
    course_id: str
    question: str = Field(min_length=1, max_length=800)


class Ask(Query):
    mode: Literal["strict", "expand"] = "strict"
    thread_id: str | None = None


class Config(Input):
    size: int = Field(512, ge=64, le=1024)
    overlap: int = Field(64, ge=0, le=512)
    strategy: Literal["dense", "bm25", "hybrid"] = "hybrid"
    top_k: int = Field(5, ge=1, le=20)
    candidates: int = Field(20, ge=1, le=80)
    threshold: float = Field(0.35, ge=0.05, le=1)
    rerank: bool = False

    @model_validator(mode="after")
    def validate_limits(self):
        if self.overlap > self.size // 2 or self.top_k > self.candidates:
            raise ValueError("重叠不得超过切片一半，Top-K 不得超过候选数")
        return self


class Search(Query):
    config: Config = Field(default_factory=Config)
