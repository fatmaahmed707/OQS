"""Pure unit tests for input validation."""
import unittest

from app.services.validation import ValidationError, validate_question, validate_quiz, validate_registration

CH = [{"choice_text": "a", "is_correct": True}, {"choice_text": "b", "is_correct": False}]


class RegistrationTests(unittest.TestCase):
    def ok(self, **over):
        d = {"username": "alice_1", "email": "Alice@Example.com", "password": "Passw0rd123"}
        d.update(over)
        return validate_registration(d)

    def test_valid_and_email_lowercased(self):
        self.assertEqual(self.ok(), ("alice_1", "alice@example.com", "Passw0rd123"))

    def test_rejections(self):
        for over in ({"username": "ab"}, {"username": "bad name"}, {"email": "nope"}, {"password": "short1"},
                     {"password": "allletters"}, {"password": "12345678"}, {"username": None}, {"password": 12345678}):
            with self.assertRaises(ValidationError, msg=str(over)):
                self.ok(**over)

    def test_missing_fields(self):
        with self.assertRaises(ValidationError):
            validate_registration({})


class QuizTests(unittest.TestCase):
    def test_create(self):
        self.assertEqual(validate_quiz({"title": " T ", "description": "d"}), {"title": "T", "description": "d"})

    def test_title_required_and_limits(self):
        for bad in ({}, {"title": "  "}, {"title": "x" * 201}, {"title": 5}, {"title": "t", "is_active": "yes"}):
            with self.assertRaises(ValidationError):
                validate_quiz(bad)

    def test_partial(self):
        self.assertEqual(validate_quiz({"is_active": False}, partial=True), {"is_active": False})
        with self.assertRaises(ValidationError):
            validate_quiz({}, partial=True)


class QuestionTests(unittest.TestCase):
    def test_valid(self):
        out = validate_question({"question_text": "Q?", "choices": CH, "question_order": 2})
        self.assertEqual(out["question_order"], 2)
        self.assertEqual(len(out["choices"]), 2)

    def test_rejections(self):
        bad_cases = [
            {"choices": CH}, {"question_text": "Q"}, {"question_text": "Q", "choices": CH[:1]},
            {"question_text": "Q", "choices": [{"choice_text": "a", "is_correct": False}, {"choice_text": "b", "is_correct": False}]},
            {"question_text": "Q", "choices": [{"choice_text": "a", "is_correct": True}, {"choice_text": "b", "is_correct": True}]},
            {"question_text": "Q", "choices": [{"choice_text": "", "is_correct": True}, {"choice_text": "b"}]},
            {"question_text": "Q", "choices": CH, "question_order": 0},
            {"question_text": "Q", "choices": CH * 4},
            {"question_text": "Q", "choices": ["a", "b"]},
        ]
        for bad in bad_cases:
            with self.assertRaises(ValidationError, msg=str(bad)):
                validate_question(bad)

    def test_partial_update(self):
        self.assertEqual(validate_question({"question_text": "New"}, partial=True), {"question_text": "New"})
        with self.assertRaises(ValidationError):
            validate_question({}, partial=True)


if __name__ == "__main__":
    unittest.main()
