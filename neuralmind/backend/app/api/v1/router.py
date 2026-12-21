"""API v1 router registry."""

from fastapi import APIRouter

from app.api.v1 import auth, dashboard, documents, graph, health, notes

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(documents.router)
api_router.include_router(notes.router)
api_router.include_router(dashboard.router)
api_router.include_router(graph.router)
