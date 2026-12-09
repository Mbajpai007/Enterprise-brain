from fastapi import APIRouter
from app.api.routes.auth import router as auth_router
from app.api.routes.users import router as users_router
from app.api.routes.skills import router as skills_router
from app.api.routes.departments import router as departments_router
from app.api.routes.projects import router as projects_router
from app.api.routes.graph import router as graph_router
from app.api.routes.documents import router as documents_router
from app.api.routes.calendar import router as calendar_router
from app.api.routes.chat import router as chat_router

api_router = APIRouter()
api_router.include_router(auth_router)
api_router.include_router(users_router)
api_router.include_router(skills_router)
api_router.include_router(departments_router)
api_router.include_router(projects_router)
api_router.include_router(graph_router)
api_router.include_router(documents_router)
api_router.include_router(calendar_router)
api_router.include_router(chat_router)
