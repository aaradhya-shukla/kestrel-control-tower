"""Errors the API turns into clear client messages."""


class InvalidRequest(ValueError):
    """Unknown metric, breakdown, filter value, parameter or period."""


class OutOfScope(PermissionError):
    """The request asks for data outside the caller's region scope. Refused, never rewritten."""
