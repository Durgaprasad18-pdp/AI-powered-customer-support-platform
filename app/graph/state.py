from typing import Any, TypedDict

from sqlalchemy.orm import Session


class SupportState(TypedDict, total=False):
    db: Session
    question: str
    language: str
    history: list[tuple[str, str]]
    context: list[Any]
    steps: int
    trace: list[str]
    sources: list[dict[str, str]]
    order: dict[str, Any]
    category: str
    summary: str
    reason: str
    reply: str
    route: str
