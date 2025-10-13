from fastapi import FastAPI, File, UploadFile
from pydantic import BaseModel
from sentence_transformers import SentenceTransformer
from transformers import AutoProcessor, AutoModel
import torch
import pdfplumber
from PIL import Image
import io
import requests

app = FastAPI()

# Modelo de texto
text_model = SentenceTransformer('all-MiniLM-L6-v2')

# Modelo multimodal Hugging Face
processor = AutoProcessor.from_pretrained("openai/clip-vit-base-patch32")
multimodal_model = AutoModel.from_pretrained("openai/clip-vit-base-patch32")

# ----------- Endpoints existentes -----------

class TextRequest(BaseModel):
    text: str

@app.post("/embed")
def embed_text(request: TextRequest):
    embedding = text_model.encode(request.text).tolist()
    return {"embedding": embedding}

# ----------- Endpoint multimodal -----------

@app.post("/multimodal")
async def multimodal(file: UploadFile = File(...)):
    content_type = file.content_type
    raw = await file.read()

    if content_type.startswith("image/"):
        img = Image.open(io.BytesIO(raw)).convert("RGB")
        inputs = processor(images=img, return_tensors="pt")
    elif content_type == "application/pdf":
        text = ""
        with pdfplumber.open(io.BytesIO(raw)) as pdf:
            for page in pdf.pages:
                text += page.extract_text() + " "
        inputs = processor(text=[text], return_tensors="pt")
    else:  # Texto plano
        inputs = processor(text=[raw.decode("utf-8")], return_tensors="pt")
    
    with torch.no_grad():
        outputs = multimodal_model(**inputs)
        embedding = outputs.last_hidden_state.mean(dim=1).squeeze().tolist()
    
    return {"embedding": embedding}

# ----------- Endpoint /query para Open WebUI -----------

class QueryRequest(BaseModel):
    text: str
    file: UploadFile | None = None  # opcional, para multimodal

@app.post("/query")
async def query_flow(request: QueryRequest):
    # 1️⃣ Generar embedding
    if request.file:
        # Multimodal
        embedding_response = await multimodal(request.file)
        embedding = embedding_response["embedding"]
    else:
        # Solo texto
        embedding = text_model.encode(request.text).tolist()
    
    # 2️⃣ Buscar documentos en Qdrant
    qdrant_resp = requests.post(
        "http://qdrant:6333/collections/my_collection/points/search",
        json={
            "vector": embedding,
            "limit": 5
        }
    ).json()
    
    # 3️⃣ Preparar contexto para Ollama
    context = "\n".join([doc['payload']['text'] for doc in qdrant_resp.get('result', [])])
    prompt = f"Usando el contexto: {context}\nResponder a: {request.text}"
    
    # 4️⃣ Generar respuesta con Ollama
    ollama_resp = requests.post(
        "http://ollama-proxy:11434/generate",
        json={"prompt": prompt}
    ).json()
    
    return {"response": ollama_resp.get('output', '')}
