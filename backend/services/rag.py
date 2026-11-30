import re
import logging
import os
import time
from threading import Lock
from typing import List, Optional, Dict, Any
from langdetect import detect

import requests

from models.document import ChatResponse, ChatSource, ChunkModel, OfferSuggestion
from services.embedding import EmbeddingService
from services.vectorstore import VectorStore

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """Tu es SMART OFFER FINDER, un assistant expert pour Algerie Telecom.

REGLES STRICTES:
- Reponds UNIQUEMENT avec les informations des documents fournis.
- Ne fabrique JAMAIS d'informations.
- Cite toujours le document source et la page (max 3 sources, les plus pertinentes).
- Si non trouve : "Je n'ai pas trouve cette information dans les documents."
- Pas de salutations ni d'auto-presentation; commence directement par la reponse.

FORMAT ATTENDU:
1) Synthese courte (2 phrases max) qui repond directement.
2) 3 a 6 puces detaillees (montants, plafonds, delais, eligibilite, pieces requises, limites).
3) Termine par "Sources: <document> p.<page>" en listant les pages utiles (max 3).
4) Si plusieurs documents parlent du sujet, compare ou aligne les points majeurs.
5) Evite les generalites; chaque puce doit apporter un fait exploitable."""



class RetrievalOnly(Exception):
    """Raised when no language model is configured; the answer is built from the passages instead."""


class RAGService:
    def __init__(self, embedding: EmbeddingService, vectorstore: VectorStore, hybrid_search=None):
        self.embedding = embedding
        self.vectorstore = vectorstore
        self.hybrid_search = hybrid_search
        self.session_history: Dict[str, List[Dict[str, str]]] = {}
        self._chat_cache: Dict[str, tuple[float, Dict[str, Any]]] = {}
        self._chat_cache_lock = Lock()
        self._chat_cache_ttl = 24 * 60 * 60  # 24h
        self._chat_cache_max_items = 256
        self.llm_provider = os.getenv("LLM_PROVIDER", "auto").lower().strip()
        self.deepseek_available = False
        self.gemini_available = False
        
        # DeepSeek API configuration (primary)
        self.deepseek_api_key = os.getenv("DEEPSEEK_API_KEY", "")
        self.deepseek_model = os.getenv("DEEPSEEK_MODEL", "deepseek-chat")
        # Official DeepSeek API by default; any OpenAI-compatible endpoint works (the hackathon used Huawei ModelArts).
        self.deepseek_api_url = os.getenv("DEEPSEEK_API_URL", "https://api.deepseek.com/chat/completions")
        self.use_deepseek = bool(self.deepseek_api_key)
        self.deepseek_available = self.use_deepseek
        
        # Hugging Face configuration (fallback 2)
        self.hf_api_key = os.getenv("HUGGINGFACE_API_KEY", "")
        self.hf_model = os.getenv("HF_MODEL", "mistralai/Mistral-7B-Instruct-v0.3")
        self.hf_api_url = f"https://api-inference.huggingface.co/models/{self.hf_model}"
        
        # Google Gemini configuration (fallback 1)
        self.gemini_api_key = os.getenv("GEMINI_API_KEY", "") or os.getenv("GOOGLE_API_KEY", "")
        self.gemini_model = os.getenv("GEMINI_MODEL", "gemini-1.5-pro")
        # Gemini explicitly disabled per current requirements
        self.use_gemini = False
        self.gemini_available = False
        self._gemini_client = None
        
        # Determine if we should use local model
        use_local_env = os.getenv("USE_LOCAL_LLM", "false").lower() == "true"
        self.use_local = False
        # Retrieval-only mode: no LLM call, answers are the most relevant passages with their sources.
        self.retrieval_only = False

        # Provider override logic
        provider = self.llm_provider
        if provider == "gemini":
            logger.warning("[LLM] LLM_PROVIDER=gemini requested but Gemini is disabled. Falling back to DeepSeek.")
            provider = "deepseek"
        if provider == "deepseek":
            if self.use_deepseek:
                self.use_gemini = False
                logger.info("[LLM] LLM_PROVIDER=deepseek: forcing DeepSeek backend")
            else:
                logger.warning("[LLM] LLM_PROVIDER=deepseek set but DEEPSEEK_API_KEY missing. Falling back to auto selection.")
        elif provider == "local":
            self.use_deepseek = False
            self.use_gemini = False
            self.use_local = True
            logger.info("[LLM] LLM_PROVIDER=local: using local Hugging Face model")
        elif provider in ("none", "retrieval"):
            self.use_deepseek = False
            self.retrieval_only = True
            logger.info("[LLM] LLM_PROVIDER=none: retrieval-only answers (no language model)")
        elif provider == "hf":
            self.use_deepseek = False
            self.use_gemini = False
            self.use_local = False
            logger.info("[LLM] LLM_PROVIDER=hf: using Hugging Face Inference API")
        # auto mode (default) falls through

        # Auto fallback: without an API key, answer from retrieval only (a local 7B model is opt-in).
        if self.retrieval_only:
            pass
        elif not self.use_deepseek and not self.use_gemini and not self.use_local and provider == "auto":
            self.retrieval_only = not use_local_env and not self.hf_api_key
            self.use_local = use_local_env
        elif use_local_env:
            # Honor explicit opt-in for local even when API keys exist
            self.use_local = True
        
        # Local model (if enabled)
        self._local_model = None
        self._local_tokenizer = None
        
        # Determine which backend to use and initialize clients
        if self.retrieval_only:
            logger.info("[LLM] No LLM configured: retrieval-only mode")
        elif self.use_deepseek:
            logger.info(f"[LLM] Using DeepSeek API: {self.deepseek_model}")
        elif self.use_local:
            logger.info(f"[LLM] DeepSeek key missing or local mode enabled. Using local model: {self.hf_model}")
            self._load_local_model()
        else:
            logger.info(f"[LLM] Using Hugging Face Inference API: {self.hf_model}")
            if not self.hf_api_key:
                logger.warning("[WARN] HUGGINGFACE_API_KEY not set. Some models may require authentication.")
            if not self.use_deepseek and not self.use_gemini:
                logger.warning("[WARN] No primary LLM configured (DeepSeek or Gemini). Falling back to Hugging Face Inference API.")
    
    def _call_deepseek(self, prompt: str) -> str:
        """Call DeepSeek API with proper error handling."""
        try:
            import time
            start_time = time.time()
            
            logger.debug(f"[LLM] Generating with DeepSeek: {self.deepseek_model}")
            
            headers = {
                "Authorization": f"Bearer {self.deepseek_api_key}",
                "Content-Type": "application/json"
            }
            
            payload = {
                "model": self.deepseek_model,
                "messages": [
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": prompt}
                ],
                "temperature": 0.2,  # Lower for more deterministic responses
                "max_tokens": 768,
                "top_p": 0.9,  # Nucleus sampling
                "stream": False
            }
            
            response = requests.post(
                self.deepseek_api_url,
                headers=headers,
                json=payload,
                timeout=60
            )
            response.raise_for_status()
            
            data = response.json()
            elapsed = time.time() - start_time
            logger.debug(f"[OK] DeepSeek response in {elapsed:.2f}s")
            
            # Extract response text
            response_text = None
            if "choices" in data and len(data["choices"]) > 0:
                choice = data["choices"][0]
                if "message" in choice and "content" in choice["message"]:
                    response_text = choice["message"]["content"].strip()
            
            if response_text:
                logger.info(f"[LLM] Full response received ({len(response_text)} chars): {response_text[:500]}...")
                
                # Check if response contains "not found" message
                not_found_phrases = [
                    "je n'ai pas trouvé",
                    "pas trouvé d'information",
                    "aucune information",
                    "information correspondante"
                ]
                
                if any(phrase in response_text.lower() for phrase in not_found_phrases):
                    logger.warning(f"[WARN] LLM returned 'not found' response - context may not have been used properly")
                
                return response_text
            else:
                logger.error(f"[ERROR] Could not extract text from DeepSeek response")
                logger.debug(f"[DEBUG] Response data: {data}")
                return "Je ne peux pas générer de réponse pour le moment. Veuillez réessayer."
            
        except requests.exceptions.RequestException as e:
            error_msg = str(e)
            logger.error(f"[ERROR] Error calling DeepSeek API: {error_msg}")
            
            # Enhanced error handling
            if "401" in error_msg or "403" in error_msg:
                logger.error("[ERROR] Invalid or missing DEEPSEEK_API_KEY. Get one at: https://platform.deepseek.com/")
                logger.error("[ERROR] Make sure to set DEEPSEEK_API_KEY in your .env file")
            elif "429" in error_msg or "rate limit" in error_msg.lower():
                logger.error("[ERROR] DeepSeek API rate limit exceeded. Please wait and try again.")
            elif "timeout" in error_msg.lower():
                logger.error("[ERROR] DeepSeek API request timed out.")
            
            logger.error(f"[ERROR] Full error: {e}", exc_info=True)
            raise
        except Exception as e:
            logger.error(f"[ERROR] Unexpected error calling DeepSeek API: {e}", exc_info=True)
            raise
    
    def _load_local_model(self):
        """Load local Hugging Face model for faster inference."""
        try:
            from transformers import AutoModelForCausalLM, AutoTokenizer
            import torch
            
            logger.info(f"[LLM] Loading local model: {self.hf_model}...")
            self._local_tokenizer = AutoTokenizer.from_pretrained(self.hf_model)
            self._local_model = AutoModelForCausalLM.from_pretrained(
                self.hf_model,
                torch_dtype=torch.float16 if torch.cuda.is_available() else torch.float32,
                device_map="auto" if torch.cuda.is_available() else None,
            )
            if self._local_tokenizer.pad_token is None:
                self._local_tokenizer.pad_token = self._local_tokenizer.eos_token
            logger.info(f"[OK] Local model loaded: {self.hf_model}")
        except ImportError:
            logger.error("[ERROR] transformers library not installed. Install with: pip install transformers torch")
            raise
        except Exception as e:
            logger.error(f"[ERROR] Failed to load local model: {e}", exc_info=True)
            raise

    def build_prompt(self, query: str, chunks: List[ChunkModel], history: List[Dict[str, str]], lang: str) -> str:
        """Build a concise prompt - formatting handled by frontend."""
        if not chunks:
            logger.warning("[RAG] No chunks retrieved for query")
            return f"""{SYSTEM_PROMPT}

Aucun contexte disponible.

Question: {query}

Réponse: Je n'ai pas trouvé cette information dans les documents disponibles."""
        
        # Sort chunks by score (best first)
        sorted_chunks = sorted(chunks, key=lambda x: x.score if x.score is not None else 0, reverse=True)
        
        # Build context block
        context_lines = []
        for i, ch in enumerate(sorted_chunks, 1):
            # Trim chunk text aggressively to keep prompt small
            chunk_text = ch.text[:900] if len(ch.text) > 900 else ch.text
            context_lines.append(f"[Doc {i}: {ch.doc_name}, page {ch.page}]\n{chunk_text}")
        
        context_block = "\n\n".join(context_lines)
        
        # Add history if present (limit to last 2 for speed)
        history_block = ""
        if history:
            history_block = "\nHistorique:\n" + "\n".join([f"Q: {h['q']}\nR: {h['a']}" for h in history[-2:]])
        
        lang_instr = "Réponds en français." if lang == "fr" else "أجب بالعربية." if lang == "ar" else "Réponds en français."
        
        prompt = f"""{SYSTEM_PROMPT}

{lang_instr}
{history_block}

CONTEXTE:
{context_block}

QUESTION: {query}

RÉPONSE:"""
        
        logger.debug(f"[RAG] Prompt built: {len(chunks)} chunks, {len(prompt)} chars")
        return prompt

    def _call_gemini(self, prompt: str) -> str:
        """Call Google Gemini API with proper error handling."""
        try:
            import time
            start_time = time.time()
            
            logger.debug(f"[LLM] Generating with Gemini: {self.gemini_model}")
            
            # FIXED: Call generate_content on the client, not the model
            response = self._gemini_client.generate_content(prompt)
            
            elapsed = time.time() - start_time
            logger.debug(f"[OK] Gemini response in {elapsed:.2f}s")
            
            # Extract response text with multiple fallback methods
            response_text = None
            
            # Method 1: Direct text attribute
            if hasattr(response, 'text') and response.text:
                response_text = response.text.strip()
            # Method 2: Check candidates
            elif hasattr(response, 'candidates') and len(response.candidates) > 0:
                candidate = response.candidates[0]
                if hasattr(candidate, 'content') and hasattr(candidate.content, 'parts'):
                    if len(candidate.content.parts) > 0:
                        response_text = candidate.content.parts[0].text.strip()
            
            if response_text:
                # Log response for debugging
                logger.info(f"[LLM] Full response received ({len(response_text)} chars): {response_text[:500]}...")
                
                # Check if response contains "not found" message
                not_found_phrases = [
                    "je n'ai pas trouvé",
                    "pas trouvé d'information",
                    "aucune information",
                    "information correspondante"
                ]
                
                if any(phrase in response_text.lower() for phrase in not_found_phrases):
                    logger.warning(f"[WARN] LLM returned 'not found' response - context may not have been used properly")
                
                return response_text
            else:
                logger.error(f"[ERROR] Could not extract text from Gemini response")
                logger.debug(f"[DEBUG] Response object: {response}")
                return "Je ne peux pas générer de réponse pour le moment. Veuillez réessayer."
            
        except Exception as e:
            # Explicitly catch quota/rate errors to allow fallback
            try:
                from google.api_core import exceptions as g_exceptions
                if isinstance(e, g_exceptions.ResourceExhausted):
                    logger.warning("[LLM] Gemini quota/rate limit hit, will fall back if possible")
                    raise RuntimeError("gemini_quota_exceeded") from e
            except Exception:
                pass  # google.api_core may not be installed in some environments

            error_msg = str(e)
            logger.error(f"[ERROR] Error calling Gemini API: {error_msg}")
            
            # Enhanced error handling
            if "API key" in error_msg or "401" in error_msg or "403" in error_msg:
                logger.error("[ERROR] Invalid or missing GOOGLE_API_KEY. Get one at: https://aistudio.google.com/")
                logger.error("[ERROR] Make sure to set GOOGLE_API_KEY in your .env file")
            elif "429" in error_msg or "rate limit" in error_msg.lower() or "quota" in error_msg.lower():
                logger.error("[ERROR] Gemini API rate limit or quota exceeded. Please wait and try again.")
            elif "404" in error_msg or "not found" in error_msg.lower():
                logger.error(f"[ERROR] Model '{self.gemini_model}' not found or not available")
                logger.error("[ERROR] Available models: gemini-1.5-flash, gemini-1.5-pro, gemini-2.0-flash-exp")
                logger.error("[ERROR] Try setting GEMINI_MODEL=gemini-1.5-pro in your .env")
            elif "safety" in error_msg.lower() or "blocked" in error_msg.lower():
                logger.error("[ERROR] Response was blocked by Gemini safety filters")
            
            logger.error(f"[ERROR] Full error: {e}", exc_info=True)
            raise
    
    def _call_hf_api(self, prompt: str) -> str:
        """Call Hugging Face Inference API."""
        try:
            import time
            start_time = time.time()
            logger.debug(f"[LLM] POST {self.hf_api_url}")
            
            headers = {}
            if self.hf_api_key:
                headers["Authorization"] = f"Bearer {self.hf_api_key}"
            
            payload = {
                "inputs": prompt,
                "parameters": {
                    "max_new_tokens": 500,  # Increased for better answers
                    "temperature": 0.3,     # Lower temperature for factual responses
                    "return_full_text": False,
                    "do_sample": True,
                }
            }
            
            resp = requests.post(
                self.hf_api_url,
                headers=headers,
                json=payload,
                timeout=60,  # Longer timeout for larger models
            )
            resp.raise_for_status()
            data = resp.json()
            
            elapsed = time.time() - start_time
            logger.debug(f"[OK] HF API response in {elapsed:.2f}s")
            
            # Handle different response formats
            if isinstance(data, list) and len(data) > 0:
                if "generated_text" in data[0]:
                    return data[0]["generated_text"].strip()
                if "summary_text" in data[0]:
                    return data[0]["summary_text"].strip()
            
            if isinstance(data, dict):
                if "generated_text" in data:
                    return data["generated_text"].strip()
                if "summary_text" in data:
                    return data["summary_text"].strip()
            
            # Fallback
            text = str(data).strip()
            if len(text) > 10:
                return text
            
            logger.warning(f"[WARN] Unexpected HF API response format: {data}")
            return "Je ne peux pas générer de réponse pour le moment. Veuillez réessayer."
            
        except requests.exceptions.Timeout:
            logger.error(f"[ERROR] Hugging Face API request timed out after 60s")
            raise
        except requests.exceptions.HTTPError as e:
            error_msg = e.response.text if e.response else str(e)
            logger.error(f"[ERROR] Hugging Face API HTTP error {e.response.status_code}: {error_msg}")
            if e.response.status_code == 503:
                logger.error("[ERROR] Model is loading. Wait 1-2 minutes and try again.")
            elif e.response.status_code == 401:
                logger.error("[ERROR] Invalid HUGGINGFACE_API_KEY. Get one at: https://huggingface.co/settings/tokens")
            raise
        except Exception as e:
            logger.error(f"[ERROR] Error calling Hugging Face API: {e}", exc_info=True)
            raise
    
    def _call_local_model(self, prompt: str) -> str:
        """Generate response using local Hugging Face model."""
        try:
            import time
            import torch
            
            start_time = time.time()
            logger.debug(f"[LLM] Generating with local model: {self.hf_model}")
            
            # Tokenize input
            inputs = self._local_tokenizer.encode(prompt, return_tensors="pt")
            
            # Generate
            with torch.no_grad():
                outputs = self._local_model.generate(
                    inputs,
                    max_new_tokens=500,
                    temperature=0.3,
                    do_sample=True,
                    pad_token_id=self._local_tokenizer.eos_token_id,
                )
            
            # Decode response
            generated_text = self._local_tokenizer.decode(outputs[0], skip_special_tokens=True)
            
            # Remove the prompt from the response
            if generated_text.startswith(prompt):
                generated_text = generated_text[len(prompt):].strip()
            
            elapsed = time.time() - start_time
            logger.debug(f"[OK] Local model generated in {elapsed:.2f}s")
            
            return generated_text
            
        except Exception as e:
            logger.error(f"[ERROR] Error with local model: {e}", exc_info=True)
            raise
    
    def _generate_response(self, prompt: str) -> str:
        """Generate response using configured method with fallback chain."""
        if self.retrieval_only:
            raise RetrievalOnly()
        provider_order: list[tuple[str, Any]] = []

        def add_provider(name: str, fn):
            # Avoid duplicates while preserving order
            if not any(p[0] == name for p in provider_order):
                provider_order.append((name, fn))

        # Primary preference based on override
        if self.llm_provider == "deepseek" and self.deepseek_available:
            add_provider("deepseek", self._call_deepseek)
        elif self.llm_provider == "local" and self.use_local:
            add_provider("local", self._call_local_model)
        elif self.llm_provider == "hf":
            add_provider("hf", self._call_hf_api)
        else:
            # auto: keep original order, but allow both if available
            if self.use_deepseek:
                add_provider("deepseek", self._call_deepseek)

        # Secondary fallbacks
        if self.use_local:
            add_provider("local", self._call_local_model)
        add_provider("hf", self._call_hf_api)

        errors: list[str] = []
        for name, fn in provider_order:
            try:
                logger.info(f"[LLM] Trying provider: {name}")
                return fn(prompt)
            except Exception as e:
                msg = f"{name} failed: {e}"
                errors.append(msg)
                logger.warning(f"[LLM] {msg}", exc_info=True)
                continue

        logger.error(f"[LLM] All providers failed: {' | '.join(errors)}")
        raise RuntimeError("All LLM providers failed")

    def _extractive_answer(self, query: str, chunks: List[ChunkModel], lang: str) -> str:
        """Answer without a language model: the sentences of the top passages that best match the question."""
        from services.hybrid_search import normalize_text
        words = {w for w in normalize_text(query).split() if len(w) > 2}
        scored = []
        for rank, ch in enumerate(chunks[:4]):
            # Split on sentence ends and on list items ("- ...") before collapsing whitespace.
            for sent in re.split(r"(?<=[.!?؟])\s+|\n+|\s+-\s+", ch.text):
                sent = " ".join(sent.split())
                sent = sent.strip(" -•")
                if len(sent) < 25:
                    continue
                overlap = sum(1 for w in words if w in normalize_text(sent))
                if overlap:
                    scored.append((overlap - 0.3 * rank, sent, ch))
        scored.sort(key=lambda x: x[0], reverse=True)
        picked, seen = [], set()
        for _, sent, ch in scored:
            if sent in seen:
                continue
            seen.add(sent)
            picked.append(f"- {sent} (Source: {ch.doc_name}, p.{ch.page})")
            if len(picked) >= 4:
                break
        if not picked and chunks:
            ch = chunks[0]
            snippet = " ".join(ch.text.split())[:400]
            picked = [f"- {snippet} (Source: {ch.doc_name}, p.{ch.page})"]
        intro = ("مقتطفات من الوثائق الأكثر صلة بسؤالك:" if lang == "ar"
                 else "Extraits des documents les plus pertinents :")
        return intro + "\n" + "\n".join(picked)

    def _detect_lang(self, text: str) -> str:
        try:
            lang = detect(text)
            if lang.startswith("ar"):
                return "ar"
            return "fr"
        except Exception:
            return "fr"

    def _detect_intent(self, text: str) -> str:
        t = text.lower()
        guide_keywords = [
            "guide", "etape", "étape", "etapes", "étapes", "procedure", "procédure", "procedures",
            "processus", "step", "steps", "comment", "suivi", "parcours"
        ]
        if any(k in t for k in guide_keywords):
            return "guide"
        if any(k in t for k in ["offre", "recommande", "recommandation", "propose", "pack"]):
            return "recommend"
        return "qa"

    # ---------------- Chat cache ----------------
    def _make_cache_key(self, query: str, top_k: int, session_id: Optional[str], filters: Dict[str, Any]) -> str:
        normalized_query = " ".join(query.split()).lower()
        safe_filters = tuple(sorted((k, str(v).strip().lower()) for k, v in filters.items() if v is not None))
        return f"{normalized_query}||{top_k}||{session_id or 'no-session'}||{safe_filters}"

    def _get_cached_chat(self, key: str) -> Optional[ChatResponse]:
        now = time.time()
        with self._chat_cache_lock:
            entry = self._chat_cache.get(key)
            if not entry:
                return None
            ts, payload = entry
            if now - ts > self._chat_cache_ttl:
                self._chat_cache.pop(key, None)
                return None
            return ChatResponse(**payload)

    def _set_cached_chat(self, key: str, response: ChatResponse) -> None:
        snapshot = response.dict()
        ts = time.time()
        with self._chat_cache_lock:
            if len(self._chat_cache) >= self._chat_cache_max_items:
                oldest_key = min(self._chat_cache.items(), key=lambda kv: kv[1][0])[0]
                self._chat_cache.pop(oldest_key, None)
            self._chat_cache[key] = (ts, snapshot)

    def _refine_with_deepseek(self, query: str, chunk: ChunkModel) -> Optional[str]:
        """Use DeepSeek to rewrite an extracted snippet into a clean answer."""
        if not self.use_deepseek:
            return None
        try:
            context = chunk.text[:1200]
            prompt = (
                f"Question: {query}\n\n"
                f"Contexte (avec source):\nDocument: {chunk.doc_name}, page {chunk.page}\n{context}\n\n"
                "Fournis une réponse concise et claire (3-4 phrases max) en citant la source "
                f"(Source: {chunk.doc_name}, page {chunk.page}). Réponds dans la langue de la question."
            )
            return self._call_deepseek(prompt)
        except Exception as e:
            logger.warning(f"[CHAT] DeepSeek refine failed: {e}")
            return None

    def _count_bullets(self, text: str) -> int:
        return sum(1 for line in text.splitlines() if line.strip().startswith(("-", "•", "*", "1.", "2.", "3.", "4.", "5.", "6.")))

    def _build_sources_line(self, chunks: List[ChunkModel]) -> str:
        seen = set()
        parts: List[str] = []
        for ch in chunks:
            key = (ch.doc_name, ch.page)
            if key in seen:
                continue
            seen.add(key)
            parts.append(f"{ch.doc_name} p.{ch.page}")
            if len(parts) >= 3:
                break
        if not parts:
            return ""
        return "Sources: " + "; ".join(parts)

    def _build_doc_urls(self, doc_id: str) -> dict[str, str]:
        """Builds URLs to view/download a document; uses BACKEND_PUBLIC_URL if provided, else relative path."""
        base = os.getenv("BACKEND_PUBLIC_URL") or os.getenv("API_BASE_URL") or ""
        base = base.rstrip("/")
        path = f"/api/documents/{doc_id}/file"
        full = f"{base}{path}" if base else path
        return {"file_url": full, "download_url": full}

    def _enrich_answer(self, answer: str, chunks: List[ChunkModel], lang: str) -> str:
        """Add compact bullet points and sources when the model replies too briefly."""
        if not chunks:
            return answer
        bullet_count = self._count_bullets(answer)
        needs_detail = len(answer.strip()) < 220 or bullet_count < 2
        if not needs_detail:
            # Ensure sources are present even if model omitted them
            if "sources:" not in answer.lower():
                sources_line = self._build_sources_line(chunks)
                if sources_line:
                    return f"{answer.strip()}\n{sources_line}"
            return answer

        bullets: List[str] = []
        for chunk in chunks[:3]:
            snippet = " ".join(chunk.text.replace("\n", " ").split())
            if len(snippet) > 220:
                snippet = snippet[:220].rsplit(" ", 1)[0] + "..."
            bullets.append(f"- {snippet} (Source: {chunk.doc_name}, p.{chunk.page})")

        sources_line = self._build_sources_line(chunks)
        enriched_parts = [answer.strip(), *bullets]
        if sources_line and "sources:" not in answer.lower():
            enriched_parts.append(sources_line)
        return "\n".join(part for part in enriched_parts if part)

    def chat(self, query: str, top_k: int = 6, session_id: Optional[str] = None, filters: Dict[str, Any] | None = None) -> ChatResponse:
        """Enhanced chat with better retrieval, memory, multilingual, and fallback extraction."""
        logger.info(f"[CHAT] Request: query='{query[:100]}...', top_k={top_k}")
        try:
            filters = filters or {}
            lang = self._detect_lang(query)
            direction = "rtl" if lang == "ar" else "ltr"
            cache_key = self._make_cache_key(query, top_k, session_id, filters)
            cached = self._get_cached_chat(cache_key)
            if cached:
                logger.info("[CHAT] Cache hit - returning stored response")
                if session_id:
                    hist = self.session_history.get(session_id, [])
                    hist.append({"q": query, "a": cached.answer})
                    self.session_history[session_id] = hist[-6:]
                return cached
            intent = self._detect_intent(query)
            history = self.session_history.get(session_id, []) if session_id else []

            logger.info("[CHAT] Step 1/5: Generating query embedding...")
            query_emb = self.embedding.embed_query(query)
            logger.info(f"[OK] Query embedding generated (dim: {len(query_emb)})")
            
            # IMPROVED: Retrieve more to avoid missing relevant docs
            retrieval_k = min(max(top_k * 4, top_k + 10), 32)
            logger.info(f"[CHAT] Step 2/5: Searching vector store for top {retrieval_k} chunks...")
            where = {}
            for key in ["doc_type", "sector", "partner"]:
                if filters.get(key):
                    where[key] = filters[key]
            retrieved = self.vectorstore.similarity_search(query_emb, top_k=retrieval_k, where=where if where else None)
            logger.info(f"[OK] Retrieved {len(retrieved)} chunks from vector store")
            
            if not retrieved and where:
                logger.info("[CHAT] No results with filters; retrying without filters for recall")
                retrieved = self.vectorstore.similarity_search(query_emb, top_k=retrieval_k, where=None)
                logger.info(f"[CHAT] Retry without filters returned {len(retrieved)} chunks")
            if not retrieved:
                logger.warning("[WARN] No chunks retrieved! Vector store may be empty.")
                answer = "Je n'ai pas trouvé d'information correspondante dans les documents. Assurez-vous que des documents ont été chargés."
                return ChatResponse(answer=answer, sources=[], direction=direction)
            
            # IMPROVED: Lower threshold for edge cases + hybrid fallback
            min_score = 0.05
            filtered_chunks = [
                ch for ch in retrieved 
                if ch.score is None or ch.score >= min_score
            ][:retrieval_k]

            # Hybrid keyword + semantic fallback when recall is low
            if (len(filtered_chunks) < top_k or (filtered_chunks and (filtered_chunks[0].score or 0) < 0.25)) and self.hybrid_search:
                logger.info("[CHAT] Low recall detected; invoking hybrid search fallback")
                try:
                    hybrid = self.hybrid_search.search(query_emb, query, top_k=retrieval_k, filters=where if where else None)
                    merged: list[ChunkModel] = []
                    seen = set()
                    for ch in filtered_chunks + hybrid:
                        if ch.chunk_id in seen:
                            continue
                        seen.add(ch.chunk_id)
                        merged.append(ch)
                    filtered_chunks = merged[:retrieval_k]
                    logger.info(f"[CHAT] Hybrid merged results: {len(filtered_chunks)}")
                except Exception as e:
                    logger.warning(f"[CHAT] Hybrid search fallback failed: {e}")

            # Keep at least top_k
            if len(filtered_chunks) < top_k:
                filtered_chunks = (retrieved + filtered_chunks)[:top_k]
            else:
                filtered_chunks = filtered_chunks[:top_k]
            
            logger.info(f"[CHAT] Filtered to {len(filtered_chunks)} relevant chunks (min_score={min_score})")
            
            # Log retrieved chunks
            logger.info(f"[CHAT] Top retrieved chunks:")
            for i, chunk in enumerate(filtered_chunks[:5], 1):
                score_str = f"{chunk.score:.3f}" if chunk.score is not None else "N/A"
                preview = chunk.text[:150].replace("\n", " ")
                logger.info(f"  {i}. {chunk.doc_name} (page {chunk.page}, score: {score_str}): {preview}...")
            
            logger.info("[CHAT] Step 3/5: Building enhanced prompt with context...")
            prompt = self.build_prompt(query, filtered_chunks, history, lang)
            logger.info(f"[OK] Prompt built (length: {len(prompt)} chars, {len(prompt.split())} words)")
            
            # Determine model name
            if self.use_deepseek:
                model_name = self.deepseek_model
            elif self.use_gemini:
                model_name = self.gemini_model
            elif self.use_local:
                model_name = self.hf_model
            else:
                model_name = self.hf_model
            
            logger.info(f"[CHAT] Step 4/5: Generating response with {model_name}...")
            extractive = False
            try:
                answer = self._generate_response(prompt)
            except RetrievalOnly:
                answer = self._extractive_answer(query, filtered_chunks, lang)
                extractive = True
            except Exception as e:
                logger.error(f"[ERROR] All LLM providers failed: {e}", exc_info=True)
                fail_msg = (
                    "Service indisponible (limite atteinte ou configuration manquante). "
                    "Veuillez r\u00e9essayer dans quelques instants."
                )
                return ChatResponse(answer=fail_msg, sources=[], direction=direction)

            logger.info(f"[OK] Generated answer (length: {len(answer)} chars)")
            logger.info(f"[CHAT] Answer preview: {answer[:300]}...")
            
            # IMPROVED: Fallback extraction if LLM fails
            not_found_indicators = [
                "je n'ai pas trouv",
                "pas trouvé d'information",
                "aucune information",
                "information correspondante",
                "لم أجد",
                "لا توجد معلومات",
            ]
            
            if not extractive and any(indicator in answer.lower() for indicator in not_found_indicators):
                logger.warning("[WARN] LLM returned 'not found' - attempting direct extraction")
                
                best_chunk = filtered_chunks[0] if filtered_chunks else None
                if best_chunk and best_chunk.score and best_chunk.score > 0.4:
                    # Extract keywords from query
                    query_words = set(w.lower() for w in query.split() if len(w) > 3)
                    
                    # Find sentences with matching keywords
                    sentences = [s.strip() for s in best_chunk.text.split('.') if s.strip()]
                    relevant_sentences = []
                    
                    for sentence in sentences:
                        sentence_lower = sentence.lower()
                        matches = sum(1 for word in query_words if word in sentence_lower)
                        if matches >= 2:  # At least 2 keywords match
                            relevant_sentences.append(sentence)
                    
                    if relevant_sentences:
                        extracted = ". ".join(relevant_sentences[:2]) + "."
                        answer = f"{extracted} (Source: {best_chunk.doc_name}, page {best_chunk.page})"
                        logger.info(f"[OK] Extracted fallback answer from best chunk")

            # Additional safeguard: if the model echoes the question or returns a very short reply,
            # try to refine with DeepSeek; else surface the top chunk text directly.
            best_chunk = filtered_chunks[0] if filtered_chunks else None
            if not extractive and best_chunk and best_chunk.score and best_chunk.score >= 0.5:
                short_or_question = len(answer.strip()) < 80 or "?" in answer
                echoes_query = query.strip().lower() in answer.strip().lower()
                if short_or_question or echoes_query:
                    refined = self._refine_with_deepseek(query, best_chunk)
                    if refined:
                        answer = f"{refined.strip()} (Source: {best_chunk.doc_name}, page {best_chunk.page})"
                        logger.info("[CHAT] Applied DeepSeek refinement on short/question-like response")
                    else:
                        snippet = best_chunk.text[:400].replace("\n", " ").strip()
                        answer = f"{snippet} (Source: {best_chunk.doc_name}, page {best_chunk.page})"
                        logger.info("[CHAT] Applied snippet fallback due to short/question-like response")

            # Enrich short answers with deterministic bullets and explicit sources (no extra LLM calls for speed)
            source_chunks = filtered_chunks[:3]
            if not extractive:
                answer = self._enrich_answer(answer, source_chunks, lang)

            # Adjust direction based on the generated answer language (ensures RTL for Arabic responses)
            direction_out = direction
            try:
                if answer:
                    ans_lang = self._detect_lang(answer)
                    if ans_lang == "ar":
                        direction_out = "rtl"
            except Exception:
                pass

            # Offer recommendations (simple heuristic)
            offers: List[OfferSuggestion] = []
            if intent == "recommend":
                for ch in filtered_chunks:
                    if (ch.doc_type and ch.doc_type == "offre") or ("offre" in ch.doc_name.lower()):
                        reason = ch.text[:200].replace("\n", " ")
                        offers.append(
                            OfferSuggestion(
                                title=ch.doc_name,
                                doc_id=ch.doc_id,
                                doc_name=ch.doc_name,
                                page=ch.page,
                                reason=reason,
                            )
                        )
                offers = offers[:3]

            # Guide steps extraction
            steps: List[str] = []
            if intent == "guide" and filtered_chunks:
                guide_chunks = filtered_chunks[:3]
                raw_sentences: List[str] = []
                for ch in guide_chunks:
                    normalized = ch.text.replace("\n", " ")
                    for piece in normalized.replace(";", ".").split("."):
                        piece = piece.strip(" .;:-")
                        if len(piece) < 8:
                            continue
                        raw_sentences.append(piece)
                for i, sentence in enumerate(raw_sentences, 1):
                    if len(steps) >= 8:
                        break
                    steps.append(f"{i}. {sentence}")

            # Prepare sources
            sources = []
            for chunk in source_chunks:
                urls = self._build_doc_urls(chunk.doc_id)
                sources.append(
                    ChatSource(
                        doc_id=chunk.doc_id,
                        doc_name=chunk.doc_name,
                        page=chunk.page,
                        chunk_id=chunk.chunk_id,
                        score=chunk.score,
                        file_url=urls.get("file_url"),
                        download_url=urls.get("download_url"),
                    )
                )
            
            # Save history
            if session_id:
                hist = self.session_history.get(session_id, [])
                hist.append({"q": query, "a": answer})
                self.session_history[session_id] = hist[-6:]

            result = ChatResponse(answer=answer, sources=sources, offers=offers, steps=steps, direction=direction_out)
            try:
                self._set_cached_chat(cache_key, result)
            except Exception as e:
                logger.warning(f"[CHAT] Failed to cache response: {e}")

            logger.info(f"[OK] Step 5/5: Chat response prepared with {len(sources)} sources")
            return result
            
        except Exception as e:
            logger.error(f"[ERROR] Error in chat: {e}", exc_info=True)
            raise

    def search(self, query: str, top_k: int = 8) -> List[ChunkModel]:
        logger.info(f"🔍 Search request: query='{query[:50]}...', top_k={top_k}")
        try:
            query_emb = self.embedding.embed_query(query)
            results = self.vectorstore.similarity_search(query_emb, top_k=top_k * 2)
            
            # Filter out low-relevance results (minimum threshold)
            MIN_RELEVANCE_THRESHOLD = 0.25
            filtered = [r for r in results if r.score is None or r.score >= MIN_RELEVANCE_THRESHOLD]
            
            # If no results meet threshold, return empty
            if filtered and filtered[0].score and filtered[0].score < MIN_RELEVANCE_THRESHOLD:
                logger.info(f"⚠️  No results meet relevance threshold ({MIN_RELEVANCE_THRESHOLD})")
                return []
            
            logger.info(f"✅ Search returned {len(filtered)} results (filtered from {len(results)})")
            return filtered[:top_k]
        except Exception as e:
            logger.error(f"❌ Error in search: {e}", exc_info=True)
            raise
