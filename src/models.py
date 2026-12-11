"""Every model is imported here, so Alembic can see all tables."""

from src.apps.ai.models import Generation
from src.apps.attempt.models import Attempt, QuizRating
from src.apps.auth.models import User
from src.apps.category.models import Category
from src.apps.content.models import ContentPage
from src.apps.file.models import File
from src.apps.quiz.models import Option, Question, Quiz
from src.common.models import Base

__all__ = [
    "Attempt",
    "Base",
    "Category",
    "ContentPage",
    "File",
    "Generation",
    "Option",
    "Question",
    "Quiz",
    "QuizRating",
    "User",
]
