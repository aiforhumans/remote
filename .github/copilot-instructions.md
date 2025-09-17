# Copilot Instructions for this workspace

This repo combines three parts: `dagger/` (Dagger engine + SDKs), `model-runner/` (Go app + Dockerfile), and `example/` (Python SDK example that builds/runs Model Runner as a Dagger service).

## Big picture
- Model Runner (Go) exposes HTTP on `MODEL_RUNNER_PORT` and Prometheus `/metrics`; image ENTRYPOINT is `/app/model-runner` with `MODELS_PATH=/models`, `LLAMA_SERVER_PATH=/app/bin`.
- The image bundles the llama.cpp server via `docker/docker-model-backend-llamacpp` (variant via `LLAMA_SERVER_VARIANT`).
- The Python example builds the image, starts it as a Dagger service, mounts a host `./models` dir to `/models`, and polls `/metrics` using a curl sidecar.
- Port defaults: Dockerfile sets `MODEL_RUNNER_PORT=12434`; Makefile/example set `MODEL_RUNNER_PORT=8080` at runtime.

## Key paths
- `model-runner/Dockerfile`: multi-stage build, sets envs and ENTRYPOINT.
- `model-runner/main.go`: routes: `/models`, `/engines/llama.cpp/v1/chat/completions`, `/metrics`; envs: `MODELS_PATH`, `MODEL_RUNNER_PORT`, `DISABLE_SERVER_UPDATE`, `DISABLE_METRICS`, `LLAMA_ARGS`.
- `example/main.py`: Dagger pipeline: `.build() -> .as_service() -> with_mounted_directory("/models", hostDir) -> with_service_binding` for healthcheck.
- `model-runner/Makefile`: `build/test/docker-build/docker-run`; `PORT` (default `8080`), mounts `$(pwd)/models-store` to `/models`.

## Core workflows
```bash
# Go build & test
cd model-runner && make build && make test

# Docker image & run (exposes TCP and mounts models)
cd model-runner && make docker-build && make docker-run PORT=8080

# Python Dagger example
python -m venv .venv && . .venv/bin/activate
pip install -e ./example && python example/main.py

# Dagger CLI (installed via install.sh)
./dagger/bin/dagger version
```

## Conventions & gotchas
- Use absolute host paths for Dagger mounts to avoid `get snapshot ... eval symlinks` errors (see `example/main.py`).
- Do not override ENTRYPOINT; set `MODEL_RUNNER_PORT` via env.
- Sidecar HTTP pattern inside the Dagger network: use `with_service_binding("runner", svc)` and curl to `http://runner:$PORT/metrics`.
- Fast startup: set `DISABLE_SERVER_UPDATE=1` (skips llama.cpp server auto-update).
- `LLAMA_ARGS` is allowed but must NOT include `--model`, `--host`, `--embeddings`, `--mmproj` (enforced in `main.go`).
- `MODELS_PATH` defaults to `/models` in the image; outside containers it falls back to `$HOME/.docker/models`.

## API quick refs
- Models: `GET /models`, `POST /models/create`, `GET|DELETE /models/{name}`
- Chat: `POST /engines/llama.cpp/v1/chat/completions`
- Metrics: `GET /metrics`
  - Note: `/models` can return `503` without a configured model distribution; `/v1/info` 404 is expected.

## Where to change what
- Orchestration & examples: `example/main.py`, `example/README.md`.
- Container build/runtime: `model-runner/Dockerfile`, `model-runner/Makefile`.
- Server logic & routes: `model-runner/main.go` and `model-runner/pkg/**`.
