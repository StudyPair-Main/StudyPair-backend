from fastapi import APIRouter

from app.api.v1.endpoints import auth, checklist, messages, notes, study_requests, topics, users

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(notes.router)
api_router.include_router(topics.router)
api_router.include_router(study_requests.router)
api_router.include_router(checklist.router)
api_router.include_router(messages.router)
