from src.core.exceptions import AppError, ConflictError, ForbiddenError, NotFoundError


class AttemptNotFoundError(NotFoundError):
    code, message = "attempt_not_found", "Attempt not found"


class AttemptFinishedError(ConflictError):
    code, message = "attempt_finished", "This attempt is already finished"


class WrongAnswerError(AppError):
    status_code, code, message = 422, "wrong_answer", "There is no such question or option"


class CannotRateError(ForbiddenError):
    code, message = "cannot_rate", "Finish someone else's quiz to rate it"
