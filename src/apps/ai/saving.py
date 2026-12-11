"""Writes the questions AI made into a quiz."""

import random
import re
from collections.abc import Iterator

from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from src.apps.ai.models import Generation
from src.apps.quiz.models import AiNote, Option, Question, Quiz, QuizStatus
from src.apps.quiz.rules import MAX_QUESTIONS
from src.apps.quiz.schemas import QuestionIn
from src.integrations.claude.schemas import AiQuestion, AiQuiz

DEFAULT_TITLE = "AI test"
# What is left of LaTeX when AI forgets to escape it in JSON: \frac becomes a form feed and "rac".
CONTROL_CHARACTERS = re.compile(r"[\x00-\x09\x0b-\x1f]")


class NoQuestionsError(Exception):
    """AI made nothing that can be saved."""


def save_questions(session: Session, generation: Generation, ai_quiz: AiQuiz) -> None:
    questions = list(build_questions(ai_quiz.questions, generation.count))
    if not questions:
        raise NoQuestionsError
    quiz = find_draft(session, generation) or create_quiz(session, generation, ai_quiz.title)
    saved, last = session.execute(
        select(func.count(), func.coalesce(func.max(Question.position), 0)).where(
            Question.quiz_id == quiz.id
        )
    ).one()
    questions = questions[: max(0, MAX_QUESTIONS - saved)]
    if not questions:
        raise NoQuestionsError
    for position, question in enumerate(questions, start=last + 1):
        question.quiz_id, question.position = quiz.id, position
        session.add(question)
    generation.quiz_id = quiz.id
    generation.created_count = len(questions)
    generation.skipped_count = len(ai_quiz.questions) - len(questions)


def build_questions(items: list[AiQuestion], max_new: int) -> Iterator[Question]:
    """Only those the author could have saved and published themselves."""
    new = 0
    for item in items:
        is_new = item.note == AiNote.GENERATED
        if is_new and new >= max_new:
            continue
        try:
            data = QuestionIn.model_validate(item)
        except ValidationError:
            continue
        if any(CONTROL_CHARACTERS.search(part.text) for part in [data, *data.options]):
            continue
        options = [option.model_dump() for option in data.options]
        if is_new:
            random.shuffle(options)  # AI tends to put the right answer first
        question = Question(
            text=data.text,
            ai_note=None if item.note == "original" else item.note,
            options=[Option(position=i, **option) for i, option in enumerate(options, start=1)],
        )
        if question.problems:
            continue
        new += is_new
        yield question


def find_draft(session: Session, generation: Generation) -> Quiz | None:
    """The quiz to add to, unless it was deleted or published in the meantime."""
    if generation.quiz_id is None:
        return None
    query = select(Quiz).where(
        Quiz.id == generation.quiz_id,
        Quiz.author_id == generation.user_id,
        Quiz.deleted_at.is_(None),
        Quiz.status == QuizStatus.DRAFT,
    )
    return session.scalar(query.with_for_update())


def create_quiz(session: Session, generation: Generation, title: str) -> Quiz:
    quiz = Quiz(
        author_id=generation.user_id,
        category_id=generation.category_id,
        title=title.replace("\x00", "").strip()[:200] or DEFAULT_TITLE,
    )
    session.add(quiz)
    session.flush()
    return quiz
