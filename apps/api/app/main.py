"""Starts the API. Run with: uv run fastapi dev app/main.py --port 8100"""

from fastapi import FastAPI

from app.routers import auth, health, tickets, users

app = FastAPI(title="Ticketing System API")
app.include_router(health.router)
app.include_router(auth.router)
app.include_router(users.router)
app.include_router(tickets.router)
