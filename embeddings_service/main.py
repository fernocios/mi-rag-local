import os
from functools import lru_cache

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from sentence_transformers import SentenceTransformer

app = FastAPI()

MODEL_NAME = os.getenv("MODEL_NAME", "sentence-transformers/all-MiniLM-L6-v2")
NORMALIZE_EMBEDDINGS = os.getenv("NORMALIZE_EMBEDDINGS", "true").lower() in {
    "1",
    "true",
    "yes",
}


@lru_cache()
def get_model() -> SentenceTransformer:
    """Load the embedding model once and cache it for subsequent requests."""
    return SentenceTransformer(MODEL_NAME)


@app.on_event("startup")
def preload_model() -> None:
    # Trigger lazy loading on startup to avoid first-request latency spikes.
    get_model()


class InputText(BaseModel):
    text: str


@app.post("/embed")
def embed_text(data: InputText):
    try:
        vector = get_model().encode(
            data.text,
            normalize_embeddings=NORMALIZE_EMBEDDINGS,
        ).tolist()
    except Exception as exc:  # pragma: no cover - defensive guard
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    return {"embedding": vector}


@app.get("/health")
def health():
    return {"status": "ok", "model": MODEL_NAME}
