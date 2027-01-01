"""Starts the API. Run with: uv run fastapi dev app/main.py --port 8100"""

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.routing import APIRoute
from sqlalchemy.exc import DataError

from app.core.config import Settings, get_settings
from app.core.errors import (
    data_error_handler,
    service_error_handler,
    validation_error_handler,
)
from app.core.logs import configure_logging, log_requests
from app.core.monitoring import init_sentry
from app.core.security_headers import security_headers
from app.routers import (
    auth,
    catalogue,
    dashboard,
    directory,
    health,
    messages,
    notifications,
    roles,
    saved_replies,
    settings,
    tags,
    tickets,
    users,
)
from app.services.errors import ServiceError


def operation_id(route: APIRoute) -> str:
    """Name each endpoint after its function (list_users, not
    list_users_api_users_get), so the generated web client reads well."""
    return route.name


def create_app(config: Settings) -> FastAPI:
    production = config.environment == "production"
    api = FastAPI(
        title="Ticketing System API",
        generate_unique_id_function=operation_id,
        # No public list of every endpoint in production.
        docs_url=None if production else "/docs",
        redoc_url=None if production else "/redoc",
        openapi_url=None if production else "/openapi.json",
        max_body_size=config.request_max_bytes,
    )
    api.middleware("http")(security_headers(production))
    api.middleware("http")(log_requests)  # added last: runs first
    api.add_exception_handler(RequestValidationError, validation_error_handler)
    api.add_exception_handler(ServiceError, service_error_handler)
    api.add_exception_handler(DataError, data_error_handler)
    api.include_router(health.router)
    api.include_router(auth.router)
    api.include_router(users.router)
    api.include_router(roles.router)
    api.include_router(directory.departments)
    api.include_router(directory.locations)
    api.include_router(directory.teams)
    api.include_router(directory.options)
    api.include_router(tickets.router)
    api.include_router(catalogue.categories)
    api.include_router(catalogue.subcategories)
    api.include_router(catalogue.services)
    api.include_router(catalogue.issue_types)
    api.include_router(catalogue.options)
    api.include_router(tags.router)
    api.include_router(dashboard.router)
    api.include_router(messages.router)
    api.include_router(notifications.router)
    api.include_router(saved_replies.router)
    api.include_router(settings.router)
    return api


configure_logging(get_settings())
init_sentry(get_settings())  # before the app, so Sentry can hook into it
app = create_app(get_settings())
