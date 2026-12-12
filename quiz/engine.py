"""Quiz session, scoring, and progress persistence."""

from __future__ import annotations

import json
import os
import random
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Iterable, Sequence

from .data import ALL_QUESTIONS, QUESTION_MAP
from .models import Question


def default_progress_path() -> Path:
    return Path(__file__).resolve().parent.parent / "progress.json"


@dataclass(frozen=True)
class Stats:
    total: int
    answered: int
    correct: int
    score: int
    max_score: int

    @property
    def accuracy(self) -> float:
        return (self.correct / self.answered * 100.0) if self.answered else 0.0

    @property
    def progress(self) -> float:
        return (self.answered / self.total * 100.0) if self.total else 0.0


class ProgressStore:
    """Persist the latest result for every question.

    A question is considered answered once ``last_choice`` is not null.
    The wrong book is derived from ``last_correct is False``.
    """

    VERSION = 1

    def __init__(self, path: Path | str | None = None) -> None:
        self.path = Path(path) if path is not None else default_progress_path()
        self.records: dict[str, dict] = {}
        self.load_warning: str | None = None
        self.last_error: str | None = None
        self._load()

    # ------------------------------------------------------------------ load
    def _load(self) -> None:
        if not self.path.exists():
            return
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
            questions = raw.get("questions", {}) if isinstance(raw, dict) else None
            if not isinstance(questions, dict):
                raise ValueError("progress.json 缺少 questions 对象")
            cleaned: dict[str, dict] = {}
            for question_id, record in questions.items():
                question = QUESTION_MAP.get(str(question_id))
                if question is None:
                    continue
                normalized = self._normalize_record(record)
                if normalized is None:
                    continue
                choice = normalized["last_choice"]
                if not isinstance(choice, int) or not 0 <= choice < len(question.options):
                    continue
                # Recompute correctness from the stored choice so a tampered or
                # outdated file cannot award points for a wrong answer.
                normalized["last_correct"] = choice == question.answer
                cleaned[str(question_id)] = normalized
            self.records = cleaned
        except (OSError, json.JSONDecodeError, ValueError, TypeError) as exc:
            self._quarantine_corrupt_file(exc)

    def _normalize_record(self, record: object) -> dict | None:
        if not isinstance(record, dict):
            return None
        attempts = record.get("attempts", 0)
        if not isinstance(attempts, int) or attempts < 0:
            attempts = 0
        last_choice = record.get("last_choice")
        if last_choice is not None and not isinstance(last_choice, int):
            last_choice = None
        last_correct = record.get("last_correct")
        if last_correct is not None and not isinstance(last_correct, bool):
            last_correct = None
        updated_at = record.get("updated_at", "")
        if not isinstance(updated_at, str):
            updated_at = ""
        if last_choice is None:
            # A record without a choice is not useful for scoring.
            return None
        return {
            "attempts": attempts,
            "last_choice": last_choice,
            "last_correct": bool(last_correct),
            "updated_at": updated_at,
        }

    def _quarantine_corrupt_file(self, exc: Exception) -> None:
        backup = self.path.with_name(self.path.name + ".bak")
        try:
            if self.path.exists():
                os.replace(self.path, backup)
            self.load_warning = (
                f"进度文件无法读取，已备份为 {backup.name}，本次从空进度开始。"
            )
        except OSError:
            self.load_warning = f"进度文件无法读取（{exc}），本次从空进度开始。"
        self.records = {}

    # ------------------------------------------------------------------ save
    def save(self) -> bool:
        self.last_error = None
        payload = {
            "version": self.VERSION,
            "questions": dict(sorted(self.records.items())),
        }
        temp_path = self.path.with_name(self.path.name + ".tmp")
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with temp_path.open("w", encoding="utf-8", newline="\n") as handle:
                json.dump(payload, handle, ensure_ascii=False, indent=2)
                handle.write("\n")
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temp_path, self.path)
            return True
        except OSError as exc:
            self.last_error = str(exc)
            try:
                if temp_path.exists():
                    temp_path.unlink()
            except OSError:
                pass
            return False

    # --------------------------------------------------------------- reading
    def get(self, question_id: str) -> dict | None:
        return self.records.get(question_id)

    def is_answered(self, question_id: str) -> bool:
        record = self.records.get(question_id)
        return bool(record and record.get("last_choice") is not None)

    def last_correct(self, question_id: str) -> bool | None:
        record = self.records.get(question_id)
        if not record:
            return None
        return record.get("last_correct")

    def last_choice(self, question_id: str) -> int | None:
        record = self.records.get(question_id)
        if not record:
            return None
        return record.get("last_choice")

    def wrong_ids(self) -> list[str]:
        return [
            question_id
            for question_id, record in self.records.items()
            if record.get("last_correct") is False and question_id in QUESTION_MAP
        ]

    # --------------------------------------------------------------- writing
    def record_answer(self, question_id: str, choice: int, correct: bool) -> None:
        previous = self.records.get(question_id, {})
        attempts = int(previous.get("attempts", 0)) + 1
        self.records[question_id] = {
            "attempts": attempts,
            "last_choice": int(choice),
            "last_correct": bool(correct),
            "updated_at": datetime.now().isoformat(timespec="seconds"),
        }
        self.save()

    def reset(self) -> None:
        self.records = {}
        self.last_error = None
        try:
            if self.path.exists():
                self.path.unlink()
        except OSError as exc:
            self.last_error = str(exc)


@dataclass(frozen=True)
class SessionStats:
    answered: int
    correct: int
    score: int
    max_score: int

    @property
    def accuracy(self) -> float:
        return (self.correct / self.answered * 100.0) if self.answered else 0.0


class PracticeSession:
    def __init__(
        self,
        title: str,
        questions: Sequence[Question],
        store: ProgressStore,
        *,
        start_index: int = 0,
    ) -> None:
        self.title = title
        self.questions = tuple(questions)
        self.store = store
        self.index = max(0, min(start_index, len(self.questions) - 1)) if self.questions else 0
        self.answers: dict[str, int] = {}
        self.correct: dict[str, bool] = {}

    # -------------------------------------------------------------- navigation
    @property
    def current(self) -> Question:
        return self.questions[self.index]

    @property
    def count(self) -> int:
        return len(self.questions)

    def has_session_answer(self, question_id: str | None = None) -> bool:
        question_id = question_id or self.current.id
        return question_id in self.answers

    def previous(self) -> bool:
        if self.index <= 0:
            return False
        self.index -= 1
        return True

    def next(self) -> bool:
        if self.index >= self.count - 1:
            return False
        self.index += 1
        return True

    # ---------------------------------------------------------------- answering
    def select(self, choice: int) -> bool:
        question = self.current
        correct = choice == question.answer
        self.answers[question.id] = choice
        self.correct[question.id] = correct
        self.store.record_answer(question.id, choice, correct)
        return correct

    def clear_session_answer(self) -> None:
        """Used when the user chooses to redo the current question."""

        self.answers.pop(self.current.id, None)
        self.correct.pop(self.current.id, None)

    # ------------------------------------------------------------------ summary
    def stats(self) -> SessionStats:
        answered = len(self.answers)
        correct = sum(1 for value in self.correct.values() if value)
        score = 0
        max_score = 0
        for question_id in self.answers:
            question = QUESTION_MAP.get(question_id)
            if question is None:
                continue
            max_score += question.score
            if self.correct.get(question_id):
                score += question.score
        return SessionStats(answered, correct, score, max_score)


def compute_stats(questions: Iterable[Question], store: ProgressStore) -> Stats:
    question_list = tuple(questions)
    answered = 0
    correct = 0
    score = 0
    max_score = 0
    for question in question_list:
        max_score += question.score
        if not store.is_answered(question.id):
            continue
        answered += 1
        if store.last_correct(question.id) is True:
            correct += 1
            score += question.score
    return Stats(
        total=len(question_list),
        answered=answered,
        correct=correct,
        score=score,
        max_score=max_score,
    )


def random_questions(count: int, *, rng: random.Random | None = None) -> tuple[Question, ...]:
    rng = rng or random.Random()
    count = max(0, min(int(count), len(ALL_QUESTIONS)))
    return tuple(rng.sample(list(ALL_QUESTIONS), count))


def wrong_questions(store: ProgressStore) -> tuple[Question, ...]:
    return tuple(
        QUESTION_MAP[question_id]
        for question_id in sorted(store.wrong_ids())
        if question_id in QUESTION_MAP
    )


def first_unanswered_index(questions: Sequence[Question], store: ProgressStore) -> int:
    for index, question in enumerate(questions):
        if not store.is_answered(question.id):
            return index
    return 0
