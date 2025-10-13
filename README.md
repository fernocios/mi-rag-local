# mi-rag-local

Proyecto local para experimentar con un pipeline RAG (Retrieval-Augmented Generation) usando contenedores Docker.

Servicios incluidos:
- Qdrant — base de datos vectorial para almacenar embeddings (puerto 6333).
- Ollama — servicio para ejecutar modelos LLM localmente (puerto 11434).
- Open WebUI — una interfaz de usuario web para interactuar con Ollama (puerto 3000).
- Redis — cache / broker.
- Postgres — base de datos relacional usada por Activepieces.
- Activepieces — orquestador/GUI (puerto 8080, opcional).
- Ollama Proxy — un proxy para Ollama.

Todo orquestado con `docker compose` desde la raíz del repositorio.

## Contenido del repositorio

- `docker-compose.yml` — definición de servicios, redes y volúmenes.

## Objetivo

Proveer un entorno local reproducible para:

- generar embeddings de texto;
- almacenarlos en Qdrant;
- recuperar documentos por similitud;
- usar Ollama para generar respuestas enriquecidas por contexto recuperado a través de Open WebUI.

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
AP_ENCRYPTION_KEY=your_encryption_key
AP_JWT_SECRET=your_jwt_secret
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

3) Ver logs de un servicio (ejemplo `qdrant`):

```sh
sudo docker logs mi-rag-local-qdrant-1
```

4) Detener y eliminar contenedores, redes y volúmenes definidos:

```sh
sudo docker compose down
```

## Puertos por defecto

- Qdrant: `localhost:6333` (API) y `localhost:6334` (gRPC)
- Ollama: `localhost:11434`
- Open WebUI: `localhost:3000`
- Activepieces UI: `localhost:8080`

## Ejemplo de flujo: generar, indexar y buscar (conceptual)

1. Generar embeddings para cada documento.
2. Insertar los vectores en Qdrant (puedes usar su API HTTP o cliente Python).
3. Para una consulta, genera embedding de la query y realiza una búsqueda por similitud en Qdrant.
4. Usa los documentos recuperados como contexto para un prompt a Ollama a través de Open WebUI y genera la respuesta final.

## Buenas prácticas y recomendaciones

- Añade healthchecks y políticas `restart: unless-stopped` en `docker-compose.yml` para que los servicios se recuperen automáticamente.
- Añade límites de recursos si trabajas con modelos grandes (memory/cpu).
- Al indexar, normaliza los vectores y guarda metadatos útiles (source, offset, chunk_id).
- Implementa un pipeline de ingestión offline (chunking de docs, limpieza, embeddings, insert).

## Troubleshooting (problemas comunes)

- Puerto ya en uso:
  - Usa `sudo lsof -i :<port>` o cambia el mapeo en `docker-compose.yml`.

- El contenedor inicia pero la app falla:
  - `sudo docker logs <container>` para ver el stacktrace.
  - Si es por dependencias, reconstruye la imagen: `sudo docker compose build <service-name>`.

## Mejoras sugeridas (próximos pasos)

1. Añadir healthchecks y restart policies en `docker-compose.yml`.
2. Añadir un script `scripts/ingest.py` para transformar y subir documentos automáticamente a Qdrant.
3. Tests unitarios y pipeline de CI.

---

Archivo generado automáticamente con la documentación completa del proyecto.
