"""HTTP entry point. Every route requires an active organization unless it says otherwise."""

from django.conf import settings
from django.db import DataError
from django.http import Http404, HttpRequest, HttpResponse
from django.views import defaults
from ninja import NinjaAPI, Router, Schema, Status
from ninja.errors import HttpError, ValidationError

from audit.api import router as audit_router
from organizations.adapters.api import router as organizations_router
from organizations.adapters.authentication import OrganizationSession
from shared.database import application_role_is_restricted, discard_changes
from shared.errors import ConflictError, DomainError, ForbiddenError, NotFoundError

api = NinjaAPI(
    title="API do serviço",
    version="1.0.0",
    auth=OrganizationSession(),
    docs_url="/docs" if settings.DEBUG else None,
    openapi_url="/openapi.json" if settings.DEBUG else None,
)

STATUS_BY_ERROR: dict[type[DomainError], int] = {
    ForbiddenError: 403,
    NotFoundError: 404,
    ConflictError: 409,
}


def error_response(
    request: HttpRequest, status: int, code: str, message: str, fields: list[str] | None = None
) -> HttpResponse:
    # Ninja turns exceptions into responses, so ATOMIC_REQUESTS would commit partial work.
    discard_changes()
    return error_body(request, status, code, message, fields)


def error_body(
    request: HttpRequest, status: int, code: str, message: str, fields: list[str] | None = None
) -> HttpResponse:
    content = {"code": code, "message": message, "fields": fields or []}
    return api.create_response(request, content, status=status)


@api.exception_handler(DomainError)
def handle_domain_error(request: HttpRequest, error: DomainError) -> HttpResponse:
    return error_response(request, STATUS_BY_ERROR[type(error)], error.code, error.message)


@api.exception_handler(ValidationError)
def handle_validation_error(request: HttpRequest, error: ValidationError) -> HttpResponse:
    fields = [".".join(str(part) for part in item["loc"]) for item in error.errors]
    return error_response(request, 422, "invalid_input", "Revise os dados enviados.", fields)


@api.exception_handler(Http404)
def handle_not_found(request: HttpRequest, error: Http404) -> HttpResponse:
    return error_response(request, 404, "not_found", "Não encontrado.")


@api.exception_handler(DataError)
def handle_unstorable_value(request: HttpRequest, error: DataError) -> HttpResponse:
    """The database cannot represent the input, such as a null character or a huge number."""
    return error_response(request, 422, "invalid_input", "Revise os dados enviados.")


@api.exception_handler(HttpError)
def handle_http_error(request: HttpRequest, error: HttpError) -> HttpResponse:
    code, message = {
        401: ("not_authenticated", "Entre na sua conta para continuar."),
        403: ("forbidden", "Ação não permitida."),
        429: ("too_many_requests", "Muitas tentativas. Aguarde um pouco."),
    }.get(error.status_code, ("request_failed", "Não foi possível concluir."))
    return error_response(request, error.status_code, code, message)


@api.exception_handler(Exception)
def handle_unexpected_error(request: HttpRequest, error: Exception) -> HttpResponse:
    raise error  # Django logs it, rolls back and answers 500, also in debug mode.


def unknown_address(request: HttpRequest, exception: Exception) -> HttpResponse:
    """Django answers before Ninja when no route matches, and the format must be the same."""
    if request.path.startswith("/api/"):
        return error_body(request, 404, "not_found", "Não encontrado.")
    return defaults.page_not_found(request, exception)


def unreadable_request(request: HttpRequest, exception: Exception) -> HttpResponse:
    if request.path.startswith("/api/"):
        return error_body(request, 400, "invalid_request", "Não foi possível ler os dados.")
    return defaults.bad_request(request, exception)


class Health(Schema):
    status: str


health_router = Router(tags=["health"])


@health_router.get("/health", auth=None, response={200: Health, 503: Health})
def health(request: HttpRequest) -> Status[Health]:
    if not application_role_is_restricted():
        return Status(503, Health(status="unsafe_database_role"))
    return Status(200, Health(status="ok"))


api.add_router("", health_router)
api.add_router("", organizations_router)
api.add_router("", audit_router)
