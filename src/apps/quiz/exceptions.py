from src.core.exceptions import AppError, ConflictError, NotFoundError


class QuizNotFoundError(NotFoundError):
    code, message = "quiz_not_found", "Quiz not found"


class QuestionNotFoundError(NotFoundError):
    code, message = "question_not_found", "Question not found"


class ImageNotFoundError(NotFoundError):
    code, message = "image_not_found", "Image not found"


class QuizNotReadyError(ConflictError):
    code, message = "quiz_not_ready", "Every question needs text, two options and a right answer"


class TooManyQuestionsError(ConflictError):
    code, message = "too_many_questions", "The quiz has too many questions"


class WrongOrderError(AppError):
    status_code, code, message = 422, "wrong_order", "List every question exactly once"
