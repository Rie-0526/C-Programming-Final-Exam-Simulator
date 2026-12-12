"""Aggregate the six question sections and assign stable IDs."""

from __future__ import annotations

from dataclasses import replace

from ..models import Question, Section
from . import arrays, functions, loops, pointers, selection, sequential, structures

_SECTION_MODULES = (
    ("seq", "顺序结构", sequential.QUESTIONS),
    ("sel", "选择结构", selection.QUESTIONS),
    ("loop", "循环结构", loops.QUESTIONS),
    ("arr", "数组", arrays.QUESTIONS),
    ("func", "函数", functions.QUESTIONS),
    ("ptr", "指针", pointers.QUESTIONS),
    ("struct", "结构体", structures.QUESTIONS),
)

EXPECTED_COUNTS = {
    "顺序结构": 30,
    "选择结构": 28,
    "循环结构": 30,
    "数组": 23,
    "函数": 19,
    "指针": 20,
    "结构体": 16,
}


def _build_sections() -> tuple[Section, ...]:
    sections: list[Section] = []
    for key, title, raw_questions in _SECTION_MODULES:
        questions: list[Question] = []
        for index, question in enumerate(raw_questions, start=1):
            questions.append(
                replace(question, id=f"{key}-{index:03d}", section=title)
            )
        sections.append(Section(key=key, title=title, questions=tuple(questions)))
    return tuple(sections)


SECTIONS: tuple[Section, ...] = _build_sections()
ALL_QUESTIONS: tuple[Question, ...] = tuple(
    question for section in SECTIONS for question in section.questions
)
QUESTION_MAP: dict[str, Question] = {question.id: question for question in ALL_QUESTIONS}
SECTION_MAP: dict[str, Section] = {section.key: section for section in SECTIONS}
TOTAL_SCORE: int = sum(question.score for question in ALL_QUESTIONS)
