from fastapi import APIRouter

from app.api.routes.health import router as health_router
from app.auth.router import router as auth_router
from app.rbac.router import router as rbac_router
from app.user_templates.router import router as user_templates_router

api_router = APIRouter()
api_router.include_router(health_router)
api_router.include_router(auth_router)
api_router.include_router(rbac_router)
api_router.include_router(user_templates_router)
