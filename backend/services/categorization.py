"""
Document categorization service using DeepSeek API.
Categories: Convention, Dépot Vente, Guide NGBSS, Offres, Offres en arabe
"""
import logging
import os
import requests
from typing import Optional
from langdetect import detect

logger = logging.getLogger(__name__)

# Valid categories
VALID_CATEGORIES = [
    "Convention",
    "Dépot Vente",
    "Guide NGBSS",
    "Offres",
    "Offres en arabe"
]


class CategorizationService:
    def __init__(self):
        self.api_key = os.getenv("DEEPSEEK_API_KEY", "")
        self.api_url = "https://api.modelarts-maas.com/v2/chat/completions"
        self.model = os.getenv("DEEPSEEK_MODEL", "deepseek-v3.1")
        self.use_api = bool(self.api_key)
        
        if not self.use_api:
            logger.warning("[CATEGORIZATION] DEEPSEEK_API_KEY not set. Using rule-based categorization.")
    
    def categorize(self, filename: str, text_sample: str, detected_lang: Optional[str] = None) -> str:
        """
        Categorize a document into one of the valid categories.
        Uses DeepSeek API if available, otherwise falls back to rule-based categorization.
        
        Args:
            filename: Name of the file
            text_sample: Sample text from the document (first few pages)
            detected_lang: Detected language (optional)
        
        Returns:
            Category name (one of VALID_CATEGORIES)
        """
        if not text_sample or len(text_sample.strip()) < 10:
            # If no text, try to categorize from filename only
            return self._categorize_from_filename(filename)
        
        # Detect language if not provided
        if not detected_lang:
            try:
                detected_lang = detect(text_sample[:500]) if text_sample else "fr"
            except Exception:
                detected_lang = "fr"
        
        # Use DeepSeek API if available
        if self.use_api:
            try:
                category = self._categorize_with_deepseek(filename, text_sample, detected_lang)
                if category in VALID_CATEGORIES:
                    logger.info(f"[CATEGORIZATION] DeepSeek categorized '{filename}' as: {category}")
                    return category
                else:
                    logger.warning(f"[CATEGORIZATION] DeepSeek returned invalid category '{category}', using fallback")
            except Exception as e:
                logger.warning(f"[CATEGORIZATION] DeepSeek API error: {e}, using fallback")
        
        # Fallback to rule-based categorization
        return self._categorize_rule_based(filename, text_sample, detected_lang)
    
    def _categorize_with_deepseek(self, filename: str, text_sample: str, lang: str) -> str:
        """Use DeepSeek API to categorize the document."""
        # Prepare prompt
        prompt = f"""Tu es un expert en classification de documents pour Algérie Télécom.
Analyse le nom du fichier et l'extrait de texte suivant, et classe le document dans UNE des catégories suivantes:
- Convention
- Dépot Vente
- Guide NGBSS
- Offres
- Offres en arabe

Nom du fichier: {filename}
Langue détectée: {lang}
Extrait de texte (premiers 2000 caractères):
{text_sample[:2000]}

Réponds UNIQUEMENT avec le nom exact de la catégorie, sans explication ni ponctuation supplémentaire."""

        try:
            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json"
            }
            
            payload = {
                "model": self.model,
                "messages": [
                    {"role": "system", "content": "Tu es un assistant expert en classification de documents. Réponds uniquement avec le nom exact de la catégorie."},
                    {"role": "user", "content": prompt}
                ],
                "temperature": 0.1,
                "max_tokens": 20
            }
            
            response = requests.post(
                self.api_url,
                headers=headers,
                json=payload,
                timeout=10
            )
            response.raise_for_status()
            
            data = response.json()
            category = data.get("choices", [{}])[0].get("message", {}).get("content", "").strip()
            
            # Clean up the response (remove quotes, extra whitespace)
            category = category.strip('"\'')
            category = category.split('\n')[0].strip()  # Take first line only
            
            logger.debug(f"[CATEGORIZATION] DeepSeek raw response: {category}")
            return category
            
        except requests.exceptions.RequestException as e:
            logger.error(f"[CATEGORIZATION] DeepSeek API request failed: {e}")
            raise
        except Exception as e:
            logger.error(f"[CATEGORIZATION] DeepSeek API error: {e}", exc_info=True)
            raise
    
    def _categorize_rule_based(self, filename: str, text_sample: str, lang: str) -> str:
        """Rule-based categorization fallback."""
        combined = (filename + " " + text_sample).lower()
        
        # Check for Arabic content
        if lang == "ar" or any(ord(char) >= 0x0600 and ord(char) <= 0x06FF for char in text_sample[:500]):
            # Check if it's an offer
            if any(kw in combined for kw in ["offre", "promo", "tarif", "prix", "forfait"]):
                return "Offres en arabe"
        
        # Check for NGBSS guides
        if any(kw in combined for kw in ["ngbss", "bss", "guide", "configuration", "installation", "procédure"]):
            if "guide" in combined or "procédure" in combined or "étape" in combined:
                return "Guide NGBSS"
        
        # Check for conventions
        if any(kw in combined for kw in ["convention", "collective", "accord", "protocole"]):
            return "Convention"
        
        # Check for Dépot Vente
        if any(kw in combined for kw in ["dépot", "depot", "vente", "dépôt", "stock"]):
            return "Dépot Vente"
        
        # Check for offers (French)
        if any(kw in combined for kw in ["offre", "promo", "tarif", "prix", "forfait", "abonnement"]):
            return "Offres"
        
        # Default fallback
        logger.warning(f"[CATEGORIZATION] Could not categorize '{filename}', defaulting to 'Offres'")
        return "Offres"
    
    def _categorize_from_filename(self, filename: str) -> str:
        """Categorize based on filename only when text is not available."""
        lower = filename.lower()
        
        if "convention" in lower:
            return "Convention"
        if "depot" in lower or "dépot" in lower or "vente" in lower:
            return "Dépot Vente"
        if "ngbss" in lower or "bss" in lower or "guide" in lower:
            return "Guide NGBSS"
        if any(kw in lower for kw in ["offre", "promo", "tarif"]):
            # Check if filename suggests Arabic
            if any(ord(char) >= 0x0600 and ord(char) <= 0x06FF for char in filename):
                return "Offres en arabe"
            return "Offres"
        
        return "Offres"  # Default

