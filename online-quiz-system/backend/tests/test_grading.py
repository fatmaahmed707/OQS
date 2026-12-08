"""Pure unit tests for grading (no database needed). Runs under pytest or unittest."""
import unittest

from app.services.grading import SubmissionError, grade_submission

# quiz: Q1 correct=10, Q2 correct=21, Q3 correct=32
QUIZ = {1: {10: True, 11: False, 12: False}, 2: {20: False, 21: True}, 3: {30: False, 31: False, 32: True}}


def ans(*pairs):
    return [{"question_id": q, "choice_id": c} for q, c in pairs]


class GradingTests(unittest.TestCase):
    def test_all_correct(self):
        r = grade_submission(QUIZ, ans((1, 10), (2, 21), (3, 32)))
        self.assertEqual((r.correct_answers, r.incorrect_answers, r.score), (3, 0, 100.0))

    def test_all_incorrect(self):
        r = grade_submission(QUIZ, ans((1, 11), (2, 20), (3, 30)))
        self.assertEqual((r.correct_answers, r.score), (0, 0.0))

    def test_some_correct_rounds_to_two_decimals(self):
        r = grade_submission(QUIZ, ans((1, 10), (2, 21), (3, 30)))
        self.assertEqual((r.total_questions, r.correct_answers, r.incorrect_answers, r.score), (3, 2, 1, 66.67))

    def test_unanswered_counts_incorrect_and_is_recorded_with_null_choice(self):
        r = grade_submission(QUIZ, ans((1, 10)))
        self.assertEqual((r.correct_answers, r.score), (1, 33.33))
        missing = [a for a in r.answers if a.question_id != 1]
        self.assertTrue(all(a.selected_choice_id is None and not a.is_correct for a in missing))
        self.assertEqual(len(r.answers), 3)

    def test_reports_correct_choice_for_review(self):
        r = grade_submission(QUIZ, ans((1, 11)))
        self.assertEqual({a.question_id: a.correct_choice_id for a in r.answers}, {1: 10, 2: 21, 3: 32})

    def test_empty_submission_rejected(self):
        for bad in ([], None, {}, "x"):
            with self.assertRaises(SubmissionError):
                grade_submission(QUIZ, bad)

    def test_invalid_choice_id(self):
        with self.assertRaises(SubmissionError):
            grade_submission(QUIZ, ans((1, 999)))

    def test_choice_belonging_to_another_question(self):
        with self.assertRaises(SubmissionError):
            grade_submission(QUIZ, ans((1, 21)))

    def test_question_belonging_to_another_quiz(self):
        with self.assertRaises(SubmissionError):
            grade_submission(QUIZ, ans((99, 10)))

    def test_duplicate_question_in_one_submission(self):
        with self.assertRaises(SubmissionError):
            grade_submission(QUIZ, ans((1, 10), (1, 11)))

    def test_non_integer_ids_rejected(self):
        for bad in ([{"question_id": "1", "choice_id": 10}], [{"question_id": 1, "choice_id": True}],
                    [{"question_id": 1}], ["nope"], [{"question_id": 1.0, "choice_id": 10}]):
            with self.assertRaises(SubmissionError):
                grade_submission(QUIZ, bad)

    def test_quiz_without_questions(self):
        with self.assertRaises(SubmissionError):
            grade_submission({}, ans((1, 10)))


if __name__ == "__main__":
    unittest.main()
