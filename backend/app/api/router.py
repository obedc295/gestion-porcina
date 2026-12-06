from fastapi import APIRouter

from app.api.v1 import (
    animals,
    auth,
    dashboard,
    expenses,
    feeding,
    feeding_programs,
    health,
    ingredients,
    production,
    recipes,
    reports,
)

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(animals.router)
api_router.include_router(ingredients.router)
api_router.include_router(recipes.router)
api_router.include_router(production.router)
api_router.include_router(feeding_programs.router)
api_router.include_router(feeding.router)
api_router.include_router(expenses.router)
api_router.include_router(reports.router)
api_router.include_router(dashboard.router)
