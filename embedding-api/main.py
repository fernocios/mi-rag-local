from fastapi import FastAPI
from pydantic import BaseModel
from sentence_transformers import SentenceTransformer

app = FastAPI()

# Carga el modelo al iniciar la aplicación
model = SentenceTransformer('all-MiniLM-L6-v2')

class EmbedRequest(BaseModel):
    text: str

@app.post("/embed")
def embed_text(request: EmbedRequest):
    embedding = model.encode(request.text).tolist()
    return {"embedding": embedding}