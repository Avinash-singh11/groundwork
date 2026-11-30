# Groundwork API image. Built by docker compose from the repo root (infra/docker-compose.yml), runs on the VM.
FROM python:3.12-slim

WORKDIR /app
# Libraries first: this layer is cached, so a code-only change rebuilds in seconds, not minutes.
COPY backend/requirements.txt backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt
COPY configs/ configs/
COPY backend/groundwork/ backend/groundwork/

# The git commit the image was built from; it goes on every Langfuse trace as the release.
ARG GIT_COMMIT=unknown
ENV GIT_COMMIT=$GIT_COMMIT

EXPOSE 8000
# -I: isolated mode, as for every script in this project. --app-dir puts backend/ on the import path.
# One worker process: the encoder model is loaded once; requests run on its thread pool (and one in-memory rate limiter).
# --proxy-headers / --forwarded-allow-ips: Caddy (Day 7) forwards each request from inside the Docker network
# (172.16.0.0/12) and puts the visitor's IP in X-Forwarded-For. Trusting that header only from Docker addresses means
# the rate limit sees the real visitor, and nobody outside can fake their IP by sending the header themselves.
CMD ["python", "-I", "-m", "uvicorn", "groundwork.api.main:app", "--app-dir", "backend", "--host", "0.0.0.0", "--port", "8000",      "--proxy-headers", "--forwarded-allow-ips", "172.16.0.0/12"]
