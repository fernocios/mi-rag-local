# 🧠 Proyecto RAG Local — Arquitectura Modular y 100 % Interconectada

Este proyecto implementa un sistema **RAG (Retrieval-Augmented Generation)** totalmente local, modular y autoalojado.  
Cada servicio corre en su propio contenedor Docker y se comunica internamente mediante una red compartida.  
No requiere conexión a servicios externos ni API Keys.

---

## 🧩 Componentes del sistema

| Servicio | Rol | Puerto (host) | Contenedor | Comunicación |
|-----------|------|----------------|-------------|---------------|
| 🧠 **Ollama** | Motor LLM local (inferencia y generación de texto) | `11434` | `ollama` | Usado por Sim y AnythingLLM |
| 📊 **Qdrant** | Base de datos vectorial | `6333` | `qdrant` | Usado por Embeddings, Sim y AnythingLLM |
| 🧬 **Embeddings Service** | API local con Hugging Face (SentenceTransformer, por defecto `sentence-transformers/all-MiniLM-L6-v2`) | `5000` | `embeddings` | Usado por Qdrant, Sim y AnythingLLM |
| ⚙️ **Sim Studio** | Orquestador de flujos y agentes IA *(profiling opcional)* | `8081` | `sim` | Usa Ollama, Qdrant y Embeddings |
| 💬 **AnythingLLM** | Interfaz de chat/documentos para usuarios finales | `3001` | `anythingllm` | Usa Ollama, Qdrant y Embeddings |

Todos están unidos mediante la red interna de Docker `mi-rag-network`.

---

## 🔗 Diagrama de arquitectura (vista lógica)

```
                 ┌───────────────────────────────┐
                 │        AnythingLLM (3001)     │
                 │   ↕︎ Frontend para usuarios    │
                 └──────────────┬────────────────┘
                                │
                                │
               ┌────────────────┴────────────────┐
               │                                 │
     ┌─────────▼─────────┐            ┌──────────▼─────────┐
     │     Sim Studio    │            │ Embeddings Service │
     │ (8081 - orquesta) │◄──────────▶│ (5000 - HF model) │
     └─────────┬─────────┘            └──────────┬─────────┘
               │                                 │
               ▼                                 ▼
        ┌──────────────┐                 ┌──────────────┐
        │    Ollama    │                 │   Qdrant     │
        │ (11434 - LLM)│                 │(6333 - vects)│
        └──────────────┘                 └──────────────┘
```

---

## ⚙️ Requisitos previos

- **Docker** y **Docker Compose** instalados.  
- **Python 3.10+** (solo si querés probar el servicio de embeddings manualmente).  
- Al menos **8 GB RAM** para correr todo con modelos livianos.

---

## 🚀 Instalación y despliegue

### 1️⃣ Clonar el repositorio

```bash
git clone https://github.com/fernocios/mi-rag-local.git
cd mi-rag-local
```

### 2️⃣ (Opcional) Configurar variables locales

Si querés sobrescribir valores (p.ej. `MODEL_NAME` o credenciales futuras), partí del ejemplo incluido:

```bash
cp .env.example .env
```

### 3️⃣ Levantar los servicios base

```bash
docker compose up -d --build
```

Esto creará 4 contenedores completamente interconectados:  
`ollama`, `qdrant`, `embeddings`, `anythingllm`.

> ℹ️ Sim Studio se distribuye desde `simstudioai/sim` en Docker Hub/GHCR.  
> La imagen no siempre está disponible públicamente; si la necesitás, consulta su repositorio o publícala en un registry accesible y ajusta `docker-compose.yml`.

### 4️⃣ Verificar el estado

```bash
docker ps
```

Deberías ver los 5 servicios en ejecución.

---

## 🌐 Accesos locales

| Servicio | URL |
|-----------|-----|
| AnythingLLM (frontend) | [http://localhost:3001](http://localhost:3001) |
| Sim Studio (backend de agentes) | [http://localhost:8081](http://localhost:8081) *(cuando se habilita el perfil `sim`)* |
| Qdrant Dashboard | [http://localhost:6333/dashboard](http://localhost:6333/dashboard) |
| Ollama API | [http://localhost:11434](http://localhost:11434) |
| Embeddings API | [http://localhost:5000/embed](http://localhost:5000/embed) |

---

## 🧪 Prueba rápida del servicio de embeddings

```bash
curl http://localhost:5000/embed \
  -H "Content-Type: application/json" \
  -d '{"text": "Hola mundo desde RAG local"}'
```

Debe devolverte un vector numérico JSON.

Chequeo de salud:

```bash
curl http://localhost:5000/health
```

---

## 🔄 Comunicación interna entre servicios

| Servicio origen | Servicio destino | Endpoint interno |
|------------------|------------------|------------------|
| Sim Studio | Ollama | `http://ollama:11434` |
| Sim Studio | Qdrant | `http://qdrant:6333` |
| Sim Studio | Embeddings | `http://embeddings:5000` |
| AnythingLLM | Ollama | `http://ollama:11434` |
| AnythingLLM | Qdrant | `http://qdrant:6333` |
| AnythingLLM | Embeddings | `http://embeddings:5000` |

> 🔸 Dentro de la red Docker, **se usa el nombre del servicio**, no `localhost`.  
> Docker resuelve automáticamente esos nombres mediante su DNS interno.

---

## 🧠 Personalización

### Cambiar modelo LLM en Ollama
```bash
ollama pull mistral
```

### Cambiar modelo de embeddings
Define el modelo vía variable de entorno antes de levantar el servicio:
```bash
echo "MODEL_NAME=nomic-ai/nomic-embed-text" >> .env
docker compose up -d --build embeddings
```
El flag `NORMALIZE_EMBEDDINGS=true` (por defecto) mantiene los vectores normalizados; cambialo en `.env` si no lo necesitás.
Si no configuras nada, el servicio utiliza `sentence-transformers/all-MiniLM-L6-v2`, que es público y ligero.

### Persistencia de datos
Los volúmenes locales garantizan que los datos no se pierdan:
- `./qdrant_data` → vectores indexados.  
- `./anythingllm_data` → documentos y sesiones.  
- `./sim_data` → configuraciones de Sim Studio.
- Volumen Docker `ollama_data` → modelos descargados por Ollama.

### Habilitar Sim Studio

1. Asegurate de tener acceso a una imagen válida (por ejemplo publicándola en un registry propio o autenticándote contra `ghcr.io` con un token de acceso personal).
2. Levantá el stack incluyendo el perfil:
   ```bash
   docker compose --profile sim up -d --build
   ```

---

## 🧰 Mantenimiento

### Detener los contenedores
```bash
docker compose down
```

### Reiniciar un servicio específico
```bash
docker compose restart qdrant
```

### Ver logs
```bash
docker compose logs -f sim
```

---

## ✅ Ventajas de esta arquitectura

- **100 % local y privada**: sin llamadas a nubes ni API externas.  
- **Totalmente modular**: cada componente puede reiniciarse o reemplazarse.  
- **Interconectada**: todos los servicios se comunican entre sí por HTTP interno.  
- **Escalable**: podés levantar instancias adicionales de Qdrant o Embeddings.  
- **Demostrable**: ideal para pruebas, demos o clientes con requerimientos on-premise.  

---

## 🧩 Estructura del proyecto

```
mi-rag-local/
│
├─ embeddings_service/
│   ├─ main.py
│   ├─ requirements.txt
│   └─ Dockerfile
│
├─ qdrant_data/
├─ sim_data/
├─ anythingllm_data/
├─ .env.example
├─ docker-compose.yml
├─ get-docker.sh
└─ README.md
```

---

## 🧾 Licencia y créditos

- **Ollama** — https://ollama.ai  
- **Qdrant** — https://qdrant.tech  
- **Sim Studio** — https://sim.ai  
- **AnythingLLM** — https://anythingllm.com  
- **SentenceTransformers / Hugging Face** — https://huggingface.co/sentence-transformers  

---

## 💬 Autor

Desarrollado por **fernocios** 🧩  
Infraestructura RAG local con Docker Compose, optimizada para entornos empresariales, privados y demostrativos.
