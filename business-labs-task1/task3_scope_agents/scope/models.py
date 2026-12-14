"""Data passed between the agents. Every hand-off is one of these typed objects, so each agent has one clear input and output."""

from __future__ import annotations

from pydantic import BaseModel, Field


class Requirement(BaseModel):
    key: str = Field(description="catalogue key, e.g. map_search")
    title: str
    quote: str = Field(description="the client's own words from the transcript")
    detail: str = ""
    priority: str = "must"  # must | nice | later


class ProductCheck(BaseModel):
    key: str
    existing_setting: bool
    source_title: str = ""
    source_url: str = ""
    note: str = ""


class Task(BaseModel):
    key: str
    title: str
    hours: float
    kind: str = Field(description="config (use a product setting) or custom (new code)")


class Scope(BaseModel):
    project: str
    version: int
    requirements: list[Requirement]
    checks: list[ProductCheck]
    tasks: list[Task]
    questions: list[str]
    out_of_scope: list[str]
    review_notes: list[str] = []
    total_hours: float = 0.0
    contingency_hours: float = 0.0


class ChangeReport(BaseModel):
    added: list[str]
    removed: list[str]
    changed: list[str]
    extra_to_quote: list[str] = Field(description="new items outside the agreed scope, to be quoted separately")
    hours_before: float
    hours_after: float
