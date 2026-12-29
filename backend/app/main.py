from fastapi import FastAPI

from app.api.v1.router import api_router

app = FastAPI(
    title="StudyPair API",
    version="1.0.0",
    description=(
        "Supabase Auth register/login endpoints and protected StudyPair profile endpoints."
    ),
    docs_url="/docs",
    redoc_url="/redoc",
)
app.include_router(api_router, prefix="/api/v1")
