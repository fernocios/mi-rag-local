# mi-rag-local

Proyecto local para experimentar con un pipeline RAG (Retrieval-Augmented Generation) usando contenedores Docker.

Servicios incluidos:
- ChromaDB — base de datos vectorial para almacenar embeddings (puerto 8000).
- Ollama — servicio para ejecutar modelos LLM localmente (puerto 11434).
- embedding-api — servicio FastAPI que genera embeddings a partir de texto (puerto 8001).
- Redis — cache / broker (opcional para workflows).
- Postgres — base de datos relacional usada por Activepieces.
- Activepieces — orquestador/GUI (puerto 8080, opcional).

Todo orquestado con `docker compose` desde la raíz del repositorio.

## Contenido del repositorio

- `docker-compose.yml` — definición de servicios, redes y volúmenes.
- `embedding-api/` — servicio que expone el endpoint `/embed`:
  - `Dockerfile` — imagen basada en Python 3.10.
  - `requirements.txt` — dependencias de Python.
  - `main.py` — aplicación FastAPI que sirve el endpoint de embeddings.

## Objetivo

Proveer un entorno local reproducible para:

- generar embeddings de texto;
- almacenarlos en ChromaDB;
- recuperar documentos por similitud;
- usar Ollama para generar respuestas enriquecidas por contexto recuperado.

## Requisitos (mínimos)

- Docker (20.10+).
- Docker Compose V2 (integrado en Docker CLI: `docker compose`).
- 4–16 GB RAM dependiendo de los modelos y datos; más memoria mejora la experiencia.

En Linux, si no quieres usar `sudo` para Docker agrega tu usuario al grupo `docker`:

```sh
sudo usermod -aG docker $USER
newgrp docker
```

## Configuración de entorno

Coloca un archivo `.env` en la raíz con las variables necesarias para `activepieces`/`postgres` (opcional):

```
AP_POSTGRES_DATABASE=activepieces
AP_POSTGRES_USERNAME=ap_user
AP_POSTGRES_PASSWORD=ap_pass
```

Estas variables son referenciadas por `docker-compose.yml`.

## Levantar el entorno

1) Construir y levantar (modo detached):

```sh
sudo docker compose up --build -d
```

2) Verificar contenedores:

```sh
sudo docker ps
```

3) Ver logs de un servicio (ejemplo `embedding-api`):

```sh
sudo docker logs mi-rag-local-embedding-api-1
```

4) Detener y eliminar contenedores, redes y volúmenes definidos:

```sh
sudo docker compose down
```

Nota: Si cambias el `Dockerfile` del `embedding-api`, añade `--build` para forzar la reconstrucción.

## Puertos por defecto

- ChromaDB: `localhost:8000`
- Embedding API: `localhost:8001`
- Ollama: `localhost:11434`
- Activepieces UI: `localhost:8080`

## Endpoints del `embedding-api`

El servicio `embedding-api` expone (por defecto) el endpoint:

- POST /embed — genera un embedding para un texto.

Request

- URL: `http://localhost:8001/embed`
- Method: `POST`
- Headers: `Content-Type: application/json`
- Body JSON: `{ "text": "Tu texto aquí" }`

Ejemplo con curl:

```sh
curl -s -X POST http://localhost:8001/embed \
  -H "Content-Type: application/json" \
  -d '{"text":"Este es un ejemplo de texto para embeber."}' | jq
```

Respuesta (JSON):

```json
{
  "embedding": [ /* vector float32 */ ]
}
```

Ejemplo rápido en Python (requests):

```py
import requests

resp = requests.post(
    'http://localhost:8001/embed',
    json={'text': 'Texto de ejemplo'}
)
resp.raise_for_status()
vec = resp.json()['embedding']
print(len(vec))
```

### Notas sobre el embedding API

- El endpoint devuelve un vector list-of-floats. Asegúrate de normalizar o convertir a numpy/float32 antes de indexar en Chroma.
- Si necesitas procesar en batch, puedes crear un endpoint adicional `/embed/batch` que reciba `{"texts": [...]}` y retorne una lista de embeddings.

## Ejemplo de flujo: generar, indexar y buscar (conceptual)

1. Generar embedding para cada documento con `embedding-api`.
2. Insertar los vectores en ChromaDB (puedes usar su API HTTP o cliente Python).
3. Para una consulta, genera embedding de la query y realiza una búsqueda por similitud en ChromaDB.
4. Usa los documentos recuperados como contexto para un prompt a Ollama y genera la respuesta final.

### Ejemplo usando Python y la API REST de Chroma (pseudo-código)

```py
import requests

# 1) generar embedding
e = requests.post('http://localhost:8001/embed', json={'text': doc_text}).json()['embedding']

# 2) insertar en Chroma (curl/http dependerá del endpoint deseado)
# Este es un ejemplo conceptual; revisa la API de ChromaDB que estés usando.
chroma_index_url = 'http://localhost:8000/collections/my_collection/points'
payload = {
    'ids': ['doc-id-1'],
    'embeddings': [e],
    'metadatas': [{'title': 'Doc 1'}],
    'documents': ['El texto completo...']
}
resp = requests.post(chroma_index_url, json=payload)
resp.raise_for_status()

# 3) búsqueda: generar embedding para la query y llamar al endpoint de similitud
q = requests.post('http://localhost:8001/embed', json={'text':'¿Cuál es la capital de Francia?'}).json()['embedding']
search_resp = requests.post('http://localhost:8000/collections/my_collection/query', json={'query_embeddings':[q], 'n_results':5})
print(search_resp.json())
```

Consulta la documentación de ChromaDB que uses; las rutas pueden variar según la versión.

## Ollama: usar los documentos recuperados como contexto

Una vez recuperados los pasajes relevantes, construye un prompt que incluya los fragmentos más relevantes y envíalo a Ollama:

```py
import requests

ollama_url = 'http://localhost:11434/v1/complete'  # ejemplo; revisa la API local de tu versión
prompt = 'Usa los siguientes documentos para responder:\n' + '\n\n'.join(top_docs) + '\n\nPregunta: ' + user_question
resp = requests.post(ollama_url, json={'model':'mistral', 'prompt':prompt})
print(resp.json())
```

## Buenas prácticas y recomendaciones

- Añade healthchecks y políticas `restart: unless-stopped` en `docker-compose.yml` para que los servicios se recuperen automáticamente.
- Añade límites de recursos si trabajas con modelos grandes (memory/cpu).
- Al indexar, normaliza los vectores y guarda metadatos útiles (source, offset, chunk_id).
- Implementa un pipeline de ingestión offline (chunking de docs, limpieza, embeddings, insert).

## Troubleshooting (problemas comunes)

- Error de import relacionado con `transformers` en Python 3.9:
  - Causa: algunas dependencias usan la sintaxis `X | None` que requiere Python >= 3.10.
  - Solución: usar `python:3.10-slim` en `embedding-api/Dockerfile` (ya aplicado en este repo).

- Puerto ya en uso:
  - Usa `sudo lsof -i :8001` o cambia el mapeo en `docker-compose.yml`.

- El contenedor inicia pero la app falla:
  - `sudo docker logs <container>` para ver el stacktrace.
  - Si es por dependencias, reconstruye la imagen: `sudo docker compose build embedding-api`.

## Mejoras sugeridas (próximos pasos)

1. Añadir healthchecks y restart policies en `docker-compose.yml`.
2. Añadir un script `scripts/ingest.py` para transformar y subir documentos automáticamente a Chroma.
3. Tests unitarios para `embedding-api` (pytest + ejemplo de request).
4. CI que construya imágenes y ejecute tests.

## Ejemplo de healthcheck sugerido (snippet para `docker-compose.yml`)

```yaml
  embedding-api:
    build: ./embedding-api
    ports:
      - "8001:8000"
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8000/health" ]
      interval: 30s
      timeout: 10s
      retries: 3
    restart: unless-stopped
```

Nota: Asegúrate de que `embedding-api` exponga `/health` o ajusta el comando del healthcheck.

## Soporte / contacto

Si quieres que implemente alguno de los siguientes elementos (elige uno o varios):

- healthchecks + restart policies en `docker-compose.yml` (los aplico directamente),
- script de ingestión `scripts/ingest.py` con ejemplo funcional para Chroma,
- tests para `embedding-api` y pipeline de CI,
- integración ejemplo completa (indexar un corpus pequeño, buscar y pedir a Ollama una respuesta).

Dime cuál prefieres y lo implemento.

---

Archivo generado automáticamente con la documentación completa del proyecto.
