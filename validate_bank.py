"""Validate the question bank without starting the interactive UI."""

from __future__ import annotations

import sys

from quiz.data import (
    ALL_QUESTIONS,
    EXPECTED_COUNTS,
    SECTIONS,
    TOTAL_SCORE,
    QUESTION_MAP,
)
from quiz.models import LETTERS


def validate() -> list[str]:
    errors: list[str] = []

    actual_counts = {section.title: len(section.questions) for section in SECTIONS}
    if actual_counts != EXPECTED_COUNTS:
        errors.append(f"章节题量不符：期望 {EXPECTED_COUNTS}，实际 {actual_counts}")

    if len(ALL_QUESTIONS) != 166:
        errors.append(f"总题量应为 166，实际为 {len(ALL_QUESTIONS)}")
    if TOTAL_SCORE != 332:
        errors.append(f"总分应为 332，实际为 {TOTAL_SCORE}")

    if len(QUESTION_MAP) != len(ALL_QUESTIONS):
        errors.append("存在重复的题目 ID")

    seen_ids: set[str] = set()
    for question in ALL_QUESTIONS:
        if not question.id:
            errors.append("存在空题目 ID")
        if question.id in seen_ids:
            errors.append(f"重复 ID：{question.id}")
        seen_ids.add(question.id)

        if not question.stem.strip():
            errors.append(f"{question.id}: 题干为空")
        if not 2 <= len(question.options) <= len(LETTERS):
            errors.append(f"{question.id}: 选项数量为 {len(question.options)}")
        if not 0 <= question.answer < len(question.options):
            errors.append(f"{question.id}: 答案下标越界")
        if not question.explanation.strip():
            errors.append(f"{question.id}: 解析为空")
        if question.score <= 0:
            errors.append(f"{question.id}: 分值必须为正数")
        if not question.source.strip():
            errors.append(f"{question.id}: 缺少来源信息")
        for index, option in enumerate(question.options):
            if not option.strip():
                errors.append(f"{question.id}: 选项 {LETTERS[index]} 为空")

    return errors


def main() -> int:
    errors = validate()
    for section in SECTIONS:
        score = sum(question.score for question in section.questions)
        print(f"{section.title:<8} {len(section.questions):>3} 题   {score:>3} 分")
    print("-" * 32)
    print(f"总计      {len(ALL_QUESTIONS):>3} 题   {TOTAL_SCORE:>3} 分")
    if errors:
        print("\n校验失败：")
        for error in errors:
            print(f"  - {error}")
        return 1
    print("\n题库校验通过。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
