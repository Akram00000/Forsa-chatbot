import logging
from typing import Dict

from fastapi import APIRouter

from models.bringers import BringersQuestionRequest, BringersResponse

logger = logging.getLogger(__name__)
router = APIRouter()


@router.post("/bringers/qa", response_model=BringersResponse)
def bringers_qna(payload: BringersQuestionRequest) -> BringersResponse:
    """
    Lightweight Q&A endpoint for team "the bringers".

    - Accepts nested questions grouped by category.
    - Flattens all questions under a single offer name in the response.
    - Generates placeholder answers (no LLM call) so the team can wire their own logic.
    """
    equipe = payload.equipe or "the bringers"
    offer_name = payload.offre or "Offre_01"

    # Flatten questions across categories, preserving question IDs
    answers: Dict[str, str] = {}
    for category_id, questions in payload.question.items():
        for qid, qtext in questions.items():
            # Simple deterministic placeholder to keep shape stable
            answers[qid] = f"Réponse générée pour [{category_id}] : {qtext}"

    logger.info(f"[BRINGERS] Q&A requested by '{equipe}' for offer '{offer_name}' with {len(answers)} questions")
    return BringersResponse(equipe=equipe, reponses={offer_name: answers})
