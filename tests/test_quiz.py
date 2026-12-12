"""Unit tests for the question bank and progress engine."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from quiz.data import (
    ALL_QUESTIONS,
    EXPECTED_COUNTS,
    QUESTION_MAP,
    SECTIONS,
    TOTAL_SCORE,
)
from quiz.engine import (
    PracticeSession,
    ProgressStore,
    compute_stats,
    first_unanswered_index,
    random_questions,
    wrong_questions,
)


class BankTests(unittest.TestCase):
    def test_expected_counts(self) -> None:
        self.assertEqual({s.title: len(s.questions) for s in SECTIONS}, EXPECTED_COUNTS)
        self.assertEqual(len(ALL_QUESTIONS), 166)
        self.assertEqual(TOTAL_SCORE, 332)
        self.assertEqual(len(QUESTION_MAP), 166)

    def test_questions_are_well_formed(self) -> None:
        for question in ALL_QUESTIONS:
            with self.subTest(question=question.id):
                self.assertTrue(question.stem)
                self.assertTrue(question.explanation)
                self.assertTrue(question.source)
                self.assertGreaterEqual(len(question.options), 2)
                self.assertLessEqual(len(question.options), 5)
                self.assertGreaterEqual(question.answer, 0)
                self.assertLess(question.answer, len(question.options))
                self.assertTrue(all(option.strip() for option in question.options))

    def test_tricky_answer_keys(self) -> None:
        expected = {
            "seq-001": "C",  # /* */
            "seq-003": "D",  # 98, c
            "seq-011": "C",  # i=30
            "seq-017": "C",  # -12 (exam convention)
            "sel-003": "A",  # 5>3>1
            "sel-018": "B",  # reversed range always false
            "loop-003": "C",  # while(m=0) zero iterations
            "loop-004": "B",  # infinite for
            "arr-007": "C",  # 3,9
            "arr-023": "C",  # 3,8
            "func-005": "D",  # uninitialized caller variable
            "func-008": "C",  # static local, 6
            "ptr-013": "C",  # array of pointers
            "ptr-016": "C",  # efgh
            "struct-001": "A",  # -> before ++
            "struct-002": "D",  # std.name
            "struct-003": "D",  # needs struct keyword
            "struct-004": "C",  # c[2].name[0]
            "struct-005": "B",  # (*p).a
            "struct-006": "B",  # example is a variable
            "struct-007": "A",  # member sum
            "struct-008": "D",  # s.birth.year
            "struct-009": "D",  # stu.age
            "struct-010": "B",  # intended self pointer
            "struct-011": "D",  # insert after p
            "struct-012": "A",  # 12
            "struct-013": "D",  # 40
            "struct-014": "B",  # p->link = top
            "struct-015": "C",  # creates a cycle
            "struct-016": "D",  # p->next->n
        }
        for question_id, letter in expected.items():
            with self.subTest(question=question_id):
                self.assertEqual(QUESTION_MAP[question_id].answer_letter, letter)


class ProgressTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.path = Path(self.temp_dir.name) / "progress.json"

    def test_record_and_reload(self) -> None:
        store = ProgressStore(self.path)
        store.record_answer("seq-001", 2, True)
        self.assertTrue(self.path.exists())

        reloaded = ProgressStore(self.path)
        self.assertTrue(reloaded.is_answered("seq-001"))
        self.assertTrue(reloaded.last_correct("seq-001"))
        self.assertEqual(reloaded.last_choice("seq-001"), 2)
        self.assertEqual(reloaded.get("seq-001")["attempts"], 1)

    def test_wrong_book_is_derived_from_last_result(self) -> None:
        store = ProgressStore(self.path)
        store.record_answer("seq-002", 0, False)
        self.assertEqual([q.id for q in wrong_questions(store)], ["seq-002"])

        store.record_answer("seq-002", 3, True)
        self.assertEqual(wrong_questions(store), ())

    def test_stats(self) -> None:
        store = ProgressStore(self.path)
        store.record_answer("seq-001", 2, True)
        store.record_answer("seq-002", 0, False)
        stats = compute_stats(SECTIONS[0].questions, store)
        self.assertEqual(stats.total, 30)
        self.assertEqual(stats.answered, 2)
        self.assertEqual(stats.correct, 1)
        self.assertEqual(stats.score, 2)
        self.assertEqual(stats.max_score, 60)
        self.assertAlmostEqual(stats.accuracy, 50.0)

    def test_corrupt_file_is_quarantined(self) -> None:
        self.path.write_text("{not valid json", encoding="utf-8")
        store = ProgressStore(self.path)
        self.assertEqual(store.records, {})
        self.assertIsNotNone(store.load_warning)
        self.assertFalse(self.path.exists())
        self.assertTrue(self.path.with_name(self.path.name + ".bak").exists())

    def test_invalid_choice_is_ignored_on_load(self) -> None:
        payload = {
            "version": 1,
            "questions": {
                "seq-001": {
                    "attempts": 1,
                    "last_choice": 99,
                    "last_correct": True,
                    "updated_at": "",
                }
            },
        }
        self.path.write_text(json.dumps(payload), encoding="utf-8")
        store = ProgressStore(self.path)
        self.assertFalse(store.is_answered("seq-001"))

    def test_saved_correctness_is_recomputed(self) -> None:
        payload = {
            "version": 1,
            "questions": {
                "seq-001": {
                    "attempts": 1,
                    "last_choice": 0,
                    "last_correct": True,
                    "updated_at": "",
                }
            },
        }
        self.path.write_text(json.dumps(payload), encoding="utf-8")
        store = ProgressStore(self.path)
        self.assertFalse(store.last_correct("seq-001"))

    def test_reset_removes_file(self) -> None:
        store = ProgressStore(self.path)
        store.record_answer("seq-001", 2, True)
        self.assertTrue(self.path.exists())
        store.reset()
        self.assertEqual(store.records, {})
        self.assertFalse(self.path.exists())

    def test_session_scoring_and_first_unanswered(self) -> None:
        store = ProgressStore(self.path)
        session = PracticeSession("顺序结构", SECTIONS[0].questions[:2], store)
        self.assertEqual(session.current.id, "seq-001")
        self.assertTrue(session.select(2))
        self.assertFalse(session.select(0))
        stats = session.stats()
        self.assertEqual(stats.answered, 1)
        self.assertEqual(stats.correct, 0)
        self.assertEqual(stats.score, 0)
        self.assertEqual(stats.max_score, 2)
        self.assertEqual(first_unanswered_index(SECTIONS[0].questions, store), 1)

    def test_random_questions_are_unique(self) -> None:
        questions = random_questions(50)
        self.assertEqual(len(questions), 50)
        self.assertEqual(len({q.id for q in questions}), 50)


if __name__ == "__main__":
    unittest.main()
