"""Pure grading logic (no database access, so it is trivially unit-testable).

The route layer loads {question_id: {choice_id: is_correct}} for the quiz from
PostgreSQL and passes it here together with the student's raw answers.
"""
from dataclasses import dataclass, field


class SubmissionError(ValueError):
    """Raised when a submission is malformed or references foreign objects."""


@dataclass
class GradedAnswer:
    question_id: int
    selected_choice_id: "int | None"
    is_correct: bool
    correct_choice_id: "int | None"


@dataclass
class GradeResult:
    total_questions: int
    correct_answers: int
    incorrect_answers: int
    score: float
    answers: list = field(default_factory=list)


def _is_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


def grade_submission(quiz_choices, answers):
    """Validate `answers` against `quiz_choices` and grade them.

    quiz_choices: {question_id: {choice_id: is_correct}} for every question in the quiz.
    answers: [{"question_id": int, "choice_id": int}, ...]
    Unanswered questions are graded as incorrect and stored with choice NULL.
    """
    if not quiz_choices:
        raise SubmissionError("This quiz has no questions.")
    if not isinstance(answers, list) or not answers:
        raise SubmissionError("'answers' must be a non-empty list.")

    selected = {}
    for item in answers:
        if not isinstance(item, dict):
            raise SubmissionError("Each answer must be an object with question_id and choice_id.")
        qid, cid = item.get("question_id"), item.get("choice_id")
        if not _is_int(qid) or not _is_int(cid):
            raise SubmissionError("question_id and choice_id must be integers.")
        if qid in selected:
            raise SubmissionError(f"Question {qid} was answered more than once.")
        if qid not in quiz_choices:
            raise SubmissionError(f"Question {qid} does not belong to this quiz.")
        if cid not in quiz_choices[qid]:
            raise SubmissionError(f"Choice {cid} is not a valid choice for question {qid}.")
        selected[qid] = cid

    graded, correct = [], 0
    for qid, choices in quiz_choices.items():
        cid = selected.get(qid)
        ok = cid is not None and choices[cid]
        correct += 1 if ok else 0
        right = next((c for c, is_right in choices.items() if is_right), None)
        graded.append(GradedAnswer(qid, cid, bool(ok), right))
    total = len(quiz_choices)
    return GradeResult(total, correct, total - correct, round(correct * 100.0 / total, 2), graded)
