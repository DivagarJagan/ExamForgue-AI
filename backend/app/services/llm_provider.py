"""Provider status reporting for ExamForge AI (Google GenAI + Local Fallback)."""

from app.config import get_settings
from app.services.google_ai import is_google_ai_available


def get_active_provider_status() -> dict:
    settings = get_settings()
    gemini_ready = is_google_ai_available()
    google_features = [
        "Gemini 2.5 Flash Multimodal OCR (scanned PDFs)" if settings.gemini_use_multimodal_ocr else None,
        "Gemini 2.5 Flash Semantic Chunking" if settings.gemini_use_semantic_chunking else None,
        f"Google {settings.gemini_embedding_model} ({settings.gemini_embedding_dimensions}-dim vectors)",
        "Gemini 2.5 Flash Structured Generation (verbatim source quotes)",
        "3-Layer Hallucination Control (Quote + Embedding + Gemini Judge)"
        if settings.gemini_use_hallucination_judge
        else "2-Layer Grounding (Quote + Embedding)",
        "Semantic Paraphrase Duplicate Detection & Auto-Repair",
    ]
    return {
        "active_provider": "google_gemini" if gemini_ready else "local_grounded_engine",
        "gemini_enabled": settings.gemini_integration_enabled,
        "gemini_configured": gemini_ready,
        "gemini_model": settings.gemini_model if gemini_ready else None,
        "embedding_model": settings.gemini_embedding_model if gemini_ready else None,
        "google_features": [f for f in google_features if f],
        "note": (
            f"Google AI active: {settings.gemini_model} + {settings.gemini_embedding_model} with automatic local fallback."
            if gemini_ready
            else "Set GEMINI_API_KEY in .env to enable Google Gemini semantic chunking, embeddings, and hallucination judge (currently using local fallback)."
        ),
    }
