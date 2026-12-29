"""Starts the API. Run with: uv run fastapi dev app/main.py --port 8100"""

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.routing import APIRoute

from app.core.errors import service_error_handler, validation_error_handler
from app.routers import (
    auth,
    contacts,
    customers,
    dashboard,
    health,
    inbound_emails,
    messages,
    notifications,
    projects,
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


app = FastAPI(title="Ticketing System API", generate_unique_id_function=operation_id)
app.add_exception_handler(RequestValidationError, validation_error_handler)
app.add_exception_handler(ServiceError, service_error_handler)
app.include_router(health.router)
app.include_router(auth.router)
app.include_router(users.router)
app.include_router(roles.router)
app.include_router(customers.router)
app.include_router(contacts.router)
app.include_router(projects.router)
app.include_router(tickets.router)
app.include_router(tags.router)
app.include_router(dashboard.router)
app.include_router(messages.router)
app.include_router(notifications.router)
app.include_router(inbound_emails.router)
app.include_router(saved_replies.router)
app.include_router(settings.router)
