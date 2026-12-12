from fastapi import APIRouter

from app.core.config import settings

router = APIRouter()


@router.get("/health")
def health_check():
    return {
        "status": "healthy",
        "application": "Documind Codebase Engine",
        "embedding_model": settings.embedding_model,
        "embedding_dim": settings.embedding_dim,
        "llm_model": settings.llm_model,
    }
