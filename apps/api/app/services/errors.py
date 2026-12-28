"""Errors that services raise. The message is safe to show to the user.

app.core.errors turns them into HTTP answers, so routers do not need
try/except for each one: NotFoundError is 404, ConflictError 409, RuleError 400.
"""


class ServiceError(Exception):
    pass


class NotFoundError(ServiceError):
    pass


class ConflictError(ServiceError):
    """The data clashes with a row that already exists (a duplicate)."""


class RuleError(ServiceError):
    """The request is valid input but breaks a business rule."""


class TooLargeError(RuleError):
    """An upload is bigger than allowed (413)."""
