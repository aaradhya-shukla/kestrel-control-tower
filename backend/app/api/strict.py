"""Unknown query parameters are refused, never ignored.

A typo or a stray parameter (`/explain?region=South&filter_region=West`) used to return 200 with
numbers that silently ignored it. Every API route now answers 400 naming the unknown parameters
and the ones it takes.
"""

from fastapi import Request
from fastapi.dependencies.models import Dependant
from fastapi.routing import APIRoute

from app.core.errors import InvalidRequest

# Routes whose extra query parameters are validated elsewhere: an analysis's own parameters
# (n, min_orders, threshold_min, ...) are checked against the registry by `bind_params`.
REGISTRY_VALIDATED = {"/analyses/{name}"}


def _query_params(dependant: Dependant) -> set[str]:
    """The query parameters a route takes, its dependencies' included (`region` via the scope)."""
    names = {p.alias for p in dependant.query_params}
    for sub in dependant.dependencies:
        names |= _query_params(sub)
    return names


def _declared(route: APIRoute) -> set[str]:
    return _query_params(route.dependant)


def reject_unknown_query_params(request: Request) -> None:
    route = request.scope.get("route")
    if not isinstance(route, APIRoute) or route.path in REGISTRY_VALIDATED:
        return
    declared = _declared(route)
    unknown = sorted(set(request.query_params) - declared)
    if unknown:
        takes = ", ".join(sorted(declared)) or "no query parameters"
        raise InvalidRequest(f"{route.path} does not take {unknown}; it takes: {takes}")
