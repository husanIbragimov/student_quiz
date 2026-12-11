"""What a quiz must have before others can solve it."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from src.apps.quiz.models import Question

MAX_QUESTIONS = 200
MIN_OPTIONS = 2
MAX_OPTIONS = 10


def question_problems(question: "Question") -> list[str]:
    """Codes of everything that keeps the question from being published."""
    problems = []
    if not (question.text.strip() or question.image_id):
        problems.append("empty_question")
    if len(question.options) < MIN_OPTIONS:
        problems.append("few_options")
    if any(not (option.text.strip() or option.image_id) for option in question.options):
        problems.append("empty_option")
    if not any(option.is_correct for option in question.options):
        problems.append("no_correct_option")
    return problems
