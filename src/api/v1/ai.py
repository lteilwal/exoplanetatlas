"""API Endpoint for exoplanet scientific AI Q&A."""

from fastapi import APIRouter
from src.schemas.ai import AIChatRequest, AIChatResponse
from src.services.ai_service import answer_planet_question

router = APIRouter(prefix="/ai", tags=["AI Service"])


@router.post("/chat", response_model=AIChatResponse)
async def chat_exoplanet_ai(request: AIChatRequest) -> AIChatResponse:
    """
    Answer an independent factual question about a specific exoplanet.
    Restricted to the selected planet and its associated star, system, and discovery records.
    """
    answer_text = await answer_planet_question(
        message=request.message,
        planet_name=request.planet_name,
    )

    return AIChatResponse(
        message=request.message,
        response=answer_text,
    )