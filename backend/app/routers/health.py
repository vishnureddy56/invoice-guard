"""Health and diagnostics endpoints."""

from fastapi import APIRouter

from app.config import get_settings
from app.models.invoice import HealthResponse

router = APIRouter(prefix="/api", tags=["health"])


@router.get("/health", response_model=HealthResponse)
def health_check() -> HealthResponse:
    """Return service status and non-sensitive AI configuration metadata."""
    settings = get_settings()
    gemini_configured = bool(
        settings.gemini_api_key and settings.gemini_api_key != "your_gemini_api_key_here"
    )
    return HealthResponse(
        status="ok",
        app_name=settings.app_name,
        version=settings.app_version,
        gemini_configured=gemini_configured,
        gemini_model=settings.gemini_model,
    )
