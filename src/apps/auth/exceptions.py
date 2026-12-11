from src.core.exceptions import ConflictError, ForbiddenError, NotFoundError, UnauthorizedError


class InvalidCredentialsError(UnauthorizedError):
    code, message = "invalid_credentials", "Email or password is wrong"


class EmailNotVerifiedError(ForbiddenError):
    code, message = "email_not_verified", "Confirm your email first"


class UserInactiveError(ForbiddenError):
    code, message = "user_inactive", "This account is disabled"


class EmailTakenError(ConflictError):
    code, message = "email_taken", "This email is already registered"


class UserNotFoundError(NotFoundError):
    code, message = "user_not_found", "User not found"


class SelfActionError(ForbiddenError):
    code, message = "self_action", "You cannot do this to your own account"
