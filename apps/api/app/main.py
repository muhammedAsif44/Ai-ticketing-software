"""Starts the API. Run with: uv run fastapi dev app/main.py --port 8100"""

from fastapi import FastAPI

from app.routers import health

app = FastAPI(title="Ticketing System API")
app.include_router(health.router)
