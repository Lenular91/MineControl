"""Expected business failures, independent from HTTP.

Each error carries a stable ``code`` for the frontend (``name_taken``,
``server_running``...) and a human message. The API layer maps the category
to a status code: not found → 404, conflict → 409, rule violation → 422,
unavailable source → 503.
"""


class ServiceError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


class NotFoundError(ServiceError):
    """The requested object does not exist."""


class ConflictError(ServiceError):
    """The request is valid but clashes with the current state."""


class RuleViolationError(ServiceError):
    """The request breaks a business rule."""


class UnavailableError(ServiceError):
    """An external source (Mojang, Paper) cannot be reached and nothing is cached."""
