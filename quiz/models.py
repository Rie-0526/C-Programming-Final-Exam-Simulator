"""Data models for the C language quiz."""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Iterable

LETTERS = "ABCDE"


@dataclass(frozen=True)
class Question:
    """A single multiple-choice question."""

    id: str
    section: str
    stem: str
    options: tuple[str, ...]
    answer: int  # 0-based index into options
    explanation: str
    code: str = ""
    score: int = 2
    source: str = ""
    note: str = ""

    @property
    def answer_letter(self) -> str:
        return LETTERS[self.answer]


@dataclass(frozen=True)
class Section:
    key: str
    title: str
    questions: tuple[Question, ...]


def q(
    stem: str,
    options: Iterable[str],
    answer: str | int,
    explanation: str,
    *,
    code: str = "",
    score: int = 2,
    source: str = "",
    note: str = "",
) -> Question:
    """Build a question whose id/section are filled in by the data aggregator."""

    opts = tuple(str(option).strip("\n") for option in options)
    if isinstance(answer, str):
        answer_index = LETTERS.index(answer.strip().upper())
    else:
        answer_index = int(answer)
    return Question(
        id="",
        section="",
        stem=stem.strip(),
        options=opts,
        answer=answer_index,
        explanation=explanation.strip(),
        code=code.strip("\n"),
        score=score,
        source=source.strip(),
        note=note.strip(),
    )


def with_identity(question: Question, *, question_id: str, section: str) -> Question:
    return replace(question, id=question_id, section=section)
