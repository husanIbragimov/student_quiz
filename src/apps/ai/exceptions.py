from src.core.exceptions import AppError, ConflictError, NotFoundError, TooManyRequestsError


class GenerationNotFoundError(NotFoundError):
    code, message = "generation_not_found", "Generation not found"


class NothingToGenerateError(AppError):
    status_code, code = 422, "nothing_to_generate"
    message = "Give a file, a prompt or a category"


class DailyLimitError(TooManyRequestsError):
    code, message = "daily_limit", "The daily limit of AI generations is reached"


class GenerationInProgressError(ConflictError):
    code, message = "generation_in_progress", "Wait until the previous generation is finished"


class QuizPublishedError(ConflictError):
    code, message = "quiz_published", "AI cannot change a published quiz"


class AiUnavailableError(AppError):
    status_code, code, message = 503, "ai_unavailable", "AI is temporarily unavailable"
