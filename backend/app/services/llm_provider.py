"""Optional LLM provider abstraction for ExamForge AI.

By default ExamForge AI runs 100% locally using deterministic source-grounded
NLP heuristics (`local_grounded_engine`) with zero external network calls or
API keys. Gemini can be enabled optionally in `.env` by setting:

    GEMINI_INTEGRATION_ENABLED=true
    GEMINI_API_KEY=<your-key>

No secrets are bundled or logged.
"""

from app.config import get_settings


def get_active_provider_status() -> dict:
    settings = get_settings()
    gemini_ready = bool(settings.gemini_integration_enabled and settings.gemini_api_key.strip())
    return {
        "active_provider": "gemini" if gemini_ready else "local_grounded_engine",
        "gemini_enabled": settings.gemini_integration_enabled,
        "gemini_configured": gemini_ready,
        "gemini_model": settings.gemini_model if gemini_ready else None,
        "note": (
            "Gemini provider configured via environment variable."
            if gemini_ready
            else "Running offline local source-grounded engine (zero API keys required)."
        ),
    }
