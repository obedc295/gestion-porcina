from fastapi import APIRouter

from app.api.v1 import animals, auth, health

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(animals.router)
