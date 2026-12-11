import pytest

from src.apps.attempt.scoring import get_grade, get_percent, score


@pytest.mark.parametrize(
    ("correct", "total", "percent", "grade"),
    [
        (25, 25, 100, 5),
        (86, 100, 86, 5),
        (85, 100, 85, 4),
        (71, 100, 71, 4),
        (70, 100, 70, 3),
        (56, 100, 56, 3),
        (55, 100, 55, 2),
        (0, 3, 0, 2),
        (2, 3, 67, 3),
        (1, 200, 1, 2),  # exactly half a percent rounds up
    ],
)
def test_grade(correct, total, percent, grade):
    assert get_percent(correct, total) == percent
    assert get_grade(percent) == grade


@pytest.mark.parametrize(
    ("chosen", "points"), [([1, 2], 1), ([2, 1], 1), ([1], 0), ([1, 2, 3], 0), ([], 0), (None, 0)]
)
def test_multiple_answers(chosen, points):
    options = [{"id": i, "is_correct": i in (1, 2)} for i in (1, 2, 3)]
    snapshot = {"questions": [{"id": 7, "options": options}]}
    result = score(snapshot, {} if chosen is None else {"7": chosen})
    assert (result.correct, result.total) == (points, 1)
