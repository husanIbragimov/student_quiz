from dataclasses import dataclass
from typing import Any

from src.core.config import settings


@dataclass(frozen=True)
class Score:
    correct: int
    total: int
    percent: int
    grade: int


def right_options(question: dict[str, Any]) -> set[int]:
    return {option["id"] for option in question["options"] if option["is_correct"]}


def get_percent(correct: int, total: int) -> int:
    return (200 * correct + total) // (2 * total)  # half a percent rounds up


def get_grade(percent: int) -> int:
    """The highest grade whose limit is reached, otherwise 2."""
    reached = [grade for grade, limit in settings.GRADE_LIMITS.items() if percent >= limit]
    return max(reached, default=2)


def score(snapshot: dict[str, Any], answers: dict[str, list[int]]) -> Score:
    """A point needs every right option and no wrong one: no partial points."""
    questions = snapshot["questions"]
    correct = sum(set(answers.get(str(q["id"]), [])) == right_options(q) for q in questions)
    percent = get_percent(correct, len(questions))
    return Score(correct, len(questions), percent, get_grade(percent))
