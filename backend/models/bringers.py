from typing import Dict, Optional

from pydantic import BaseModel, Field


class BringersQuestionRequest(BaseModel):
    """
    Input payload for The Bringers Q&A pipeline.
    Example:
    {
      "equipe": "IA_Team",
      "question": {
        "categorie_01": {
          "1": "Donnez une description du projet",
          "2": "Quelles sont les technologies utilisées ?"
        }
      }
    }
    """

    equipe: str = Field(default="the bringers", description="Nom de l'équipe")
    question: Dict[str, Dict[str, str]] = Field(
        ..., description="Dictionnaire des catégories -> questions"
    )
    offre: Optional[str] = Field(
        default=None, description="Nom de l'offre ciblée (optionnel)"
    )


class BringersResponse(BaseModel):
    """
    Output payload containing generated answers indexed by question ID.
    Example:
    {
      "equipe": "IA_Team",
      "reponses": {
        "Offre_01": {
          "1": "Réponse ...",
          "2": "Réponse ..."
        }
      }
    }
    """

    equipe: str
    reponses: Dict[str, Dict[str, str]]
