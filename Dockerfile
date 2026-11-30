# One image: builds the React app, then serves it and the FastAPI backend.
FROM node:20-alpine AS web
WORKDIR /app
COPY package*.json ./
RUN npm ci
COPY . .
RUN npm run build

FROM python:3.12-slim
WORKDIR /app/backend
ENV PYTHONUNBUFFERED=1 PORT=7860 LLM_PROVIDER=none ALLOW_UPLOADS=0 \
    SENTENCE_MODEL_NAME=sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2 HF_HOME=/app/.cache
RUN apt-get update && apt-get install -y --no-install-recommends libgl1 && rm -rf /var/lib/apt/lists/*
COPY backend/requirements.txt .
RUN pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu && \
    pip install --no-cache-dir -r requirements.txt
COPY backend .
COPY --from=web /app/dist /app/dist
# Download the embedding model at build time so the container starts quickly.
RUN python -c "import os; from sentence_transformers import SentenceTransformer; SentenceTransformer(os.environ['SENTENCE_MODEL_NAME'])"
RUN useradd -m app && mkdir -p data && chown -R app /app
USER app
EXPOSE 7860
CMD uvicorn app:app --host 0.0.0.0 --port ${PORT}
