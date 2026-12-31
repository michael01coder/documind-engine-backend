from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import health, projects, snapshots
from app.core.config import settings

app = FastAPI(
    title="Documind Codebase Engine API",
    description="AST-aware Codebase Documentation & Dual Q&A Engine",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=list(settings.cors_origins),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router)
app.include_router(projects.router)
app.include_router(snapshots.router)
