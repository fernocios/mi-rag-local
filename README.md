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
| ⚙️ **Sim Studio** | Orquestador de flujos y agentes IA | `8081` | `sim` | Usa Ollama, Qdrant, Embeddings y Sim DB |
| ⚡ **Sim Realtime** | Servidor WebSocket requerido por Sim | `8082` | `sim_realtime` | Conectado a Sim Studio |
| 🗄️ **Sim DB (Postgres + pgvector)** | Persistencia y embeddings de Sim | `5432` | `sim_db` | Consumido por Sim y Realtime |
| 💬 **AnythingLLM** | Interfaz de chat/documentos para usuarios finales | `3001` | `anythingllm` | Usa Ollama, Qdrant y Embeddings |
| 🔗 **MCP Gateway** | Expone herramientas MCP para AnythingLLM y puentea con Sim AI | `4000` | `mcp_gateway` | Recibe de AnythingLLM y reenvía a Sim |

Todos están unidos mediante la red interna de Docker `mi-rag-network`.

---

## 🔗 Diagrama de arquitectura (vista lógica)

```
                 ┌───────────────────────────────┐
                 │        AnythingLLM (3001)     │
                 │   ↕︎ Frontend para usuarios    │
                 └──────────────┬────────────────┘
                                │
                                ▼
                      ┌─────────────────────┐
                      │    MCP Gateway      │
                      │ (4000 - MCP → Sim)  │
                      └──────────┬──────────┘
                                 │
               ┌─────────────────▼─────────────────┐
               │                                   │
     ┌─────────▼─────────┐             ┌───────────▼─────────┐
     │     Sim Studio    │             │ Embeddings Service  │
     │ (8081 - orquesta) │◄───────────▶│ (5000 - HF model)  │
     └─────────┬─────────┘             └───────────┬─────────┘
               │                                   │
               ▼                                   ▼
        ┌──────────────┐                    ┌──────────────┐
        │    Ollama    │                    │   Qdrant     │
        │ (11434 - LLM)│                    │(6333 - vects)│
        └──────────────┘                    └──────────────┘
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

Si querés sobrescribir valores (p.ej. `MODEL_NAME` o credenciales para Sim AI), partí del ejemplo incluido:

```bash
cp .env.example .env
```

### 3️⃣ Autenticarse en GitHub Container Registry (GHCR)

Sim Studio publica sus imágenes en `ghcr.io`. Autenticá Docker una vez (reemplazá `<usuario>` y `<token>` por tus datos de GitHub):

```bash
echo <token_personal_con_read_packages> | docker login ghcr.io -u <usuario> --password-stdin
```

Los tokens clásicos necesitan, como mínimo, el scope `read:packages`.

### 4️⃣ Levantar los servicios base

```bash
docker compose up -d --build
```

Esto creará 8 contenedores completamente interconectados:  
`ollama`, `qdrant`, `embeddings`, `sim`, `sim_realtime`, `sim_db`, `anythingllm`, `mcp_gateway`.  
`sim_migrations` se ejecuta una sola vez para preparar la base de datos.

> ℹ️ Sim Studio se distribuye desde `ghcr.io/simstudioai/*`.  
> Sin autenticación válida contra GHCR el stack no podrá descargar las imágenes.

### 5️⃣ Verificar el estado

```bash
docker ps
```

Deberías ver los servicios en ejecución (todos menos `sim_migrations` una vez que concluye).

---

## 🌐 Accesos locales

| Servicio | URL |
|-----------|-----|
| AnythingLLM (frontend) | [http://localhost:3001](http://localhost:3001) |
| Sim Studio (backend de agentes) | [http://localhost:8081](http://localhost:8081) |
| Sim Realtime (sockets) | [http://localhost:8082/health](http://localhost:8082/health) |
| MCP Gateway (MCP ↔ Sim AI) | [http://localhost:4000/health](http://localhost:4000/health) |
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
| Sim Studio | Sim Realtime | `http://sim_realtime:3002` |
| Sim Studio / Realtime | Sim DB | `postgresql://sim_db:5432` |
| AnythingLLM | Ollama | `http://ollama:11434` |
| AnythingLLM | Qdrant | `http://qdrant:6333` |
| AnythingLLM | Embeddings | `http://embeddings:5000` |
| AnythingLLM | MCP Gateway | `http://mcp_gateway:4000/mcp` |
| MCP Gateway | Sim Studio | `http://sim:3000/api/run` (configurable vía `SIM_AI_URL`) |

> 🔸 Dentro de la red Docker, **se usa el nombre del servicio**, no `localhost`.  
> Docker resuelve automáticamente esos nombres mediante su DNS interno.

---

## 🛠️ Configuración de MCP Gateway y Sim AI

El gateway añade compatibilidad **Model Context Protocol (MCP)** para que AnythingLLM pueda invocar flujos de Sim Studio / Sim AI como si fuesen herramientas nativas.

1. Actualizá tu `.env` (o exportá variables) con la URL del flujo de Sim AI que querés ejecutar:

   ```bash
   SIM_AI_URL=http://localhost:8081/workspace/<workspace-id>/w/<flow-id>/api/run
   ```

   - Conseguí la URL desde el botón **Share → API** dentro de Sim Studio.
   - Dentro de Docker usá el hostname `sim` y el puerto interno `3000` (ej.: `http://sim:3000/workspace/...`).
   - Si tu flujo usa clave, guardala como `SIM_AI_API_KEY` para documentarla (la versión actual del gateway no la envía todavía, pero el valor queda listo para futuras ampliaciones).

2. Volvé a levantar el stack para propagar los cambios:

   ```bash
   docker compose up -d mcp_gateway
   ```

3. En AnythingLLM, abrí **Workspace Settings → Model Context Protocol**, añadí un servidor y apuntalo a `http://mcp_gateway:4000/mcp` (desde la UI web). Una vez guardado, la herramienta `sim_ai.prompt` aparecerá para tus agentes y playbooks.

El endpoint expuesto (`/mcp`) implementa `initialize`, `tools/list` y `tools/call`. El gateway registra logs básicos en consola para ayudar a depurar solicitudes entre AnythingLLM y Sim AI.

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
- Volumen Docker `sim_postgres_data` → base de datos de Sim (Postgres + pgvector).

### Sim Studio

- Autenticá Docker contra GHCR antes de levantar el stack (`docker login ghcr.io`).
- Personalizá los secretos (`BETTER_AUTH_SECRET`, `ENCRYPTION_KEY`, `COPILOT_API_KEY`, etc.) en tu `.env` si necesitás valores distintos.
- Acceso al panel: [http://localhost:8081](http://localhost:8081). El servidor realtime expone su healthcheck en [http://localhost:8082/health](http://localhost:8082/health).
- La base Postgres con pgvector queda en el volumen `sim_postgres_data`; respaldala si querés conservar flujos y datasets de Sim.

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
- **Integrada con Sim AI vía MCP**: AnythingLLM invoca flujos de Sim como herramientas nativas.  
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
├─ services/
│   └─ mcp_gateway/
│       ├─ Dockerfile
│       ├─ requirements.txt
│       └─ app/
│           ├─ main.py
│           ├─ models.py
│           ├─ utils.py
│           └─ tests/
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
