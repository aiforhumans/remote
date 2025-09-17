import asyncio
import time
from pathlib import Path
import os

import dagger
import httpx  # kept, but not required if you prefer to remove


# Configurables
MODEL_RUNNER_DIR = "model-runner"  # relatief t.o.v. repo root (we maken er een absoluut pad van)
IMAGE_NAME = "local/model-runner:dev"
CONTAINER_PORT = 8080
HOST_PORT = 8080
MODELS_DIR = "models"  # wordt gemount als persistent storage (we maken er een absoluut pad van)


async def wait_for_service_with_curl(client: dagger.Client, svc: dagger.Service, timeout: float = 300.0) -> None:
    """Wacht tot de service HTTP endpoint reageert via een sidecar curl container."""
    start = time.time()
    curl = (
        client.container()
        .from_("curlimages/curl:8.11.1")
        .with_service_binding("runner", svc)
    )
    while time.time() - start < timeout:
        try:
            # -f: fail on HTTP errors, -sS: silent with errors
            await (
                curl.with_exec(["curl", "-sSf", f"http://runner:{CONTAINER_PORT}/metrics"]).stdout()
            )
            return
        except Exception:
            await asyncio.sleep(1)
    raise TimeoutError("Service healthcheck timeout")


async def run() -> None:
    # Bepaal repo root en absolute paden
    repo_root = Path(__file__).resolve().parents[1]
    abs_model_runner_dir = str(repo_root / MODEL_RUNNER_DIR)
    abs_models_dir = str(repo_root / MODELS_DIR)

    # Zorg dat models dir bestaat op host
    os.makedirs(abs_models_dir, exist_ok=True)

    # Init Dagger client
    async with dagger.Connection(dagger.Config(log_output=None)) as client:
        # 1) Bouw de Model Runner image vanuit lokale bron
        src = client.host().directory(abs_model_runner_dir)
        image = (
            client.container()
            .build(src)  # gebruikt Dockerfile in model-runner/
            .with_label("org.opencontainers.image.title", "docker-model-runner")
        )

        # 2) Bewaar image lokaal als OCI of laad direct (optioneel)
        #    We kunnen ook direct container starten vanuit het build-resultaat

        # 3) Maak models directory aan en mount
        host_models = client.host().directory(abs_models_dir, include=["**/*"], exclude=[])

        # 4) Start container met poort en mount
        runner = (
            image
            .with_exposed_port(CONTAINER_PORT)
            .with_mounted_directory("/models", host_models)
            .with_env_variable("MODEL_RUNNER_PORT", str(CONTAINER_PORT))
            .with_env_variable("DISABLE_SERVER_UPDATE", "1")
        )

        # 5) Run container in achtergrond en voer healthcheck uit via host
        #    We gebruiken een sidecar http client binnen Dagger om te pingen
        #    Alternatief: publiceer poort en gebruik httpx lokaal via `dagger host()`
        #    Hier kiezen we voor een simpele aanpak: we doen een HTTP call via een extra container
        svc = runner.as_service()
        await svc.start()
        try:
            print("Wachten op Model Runner binnen Dagger netwerk (polling /metrics)...")
            await wait_for_service_with_curl(client, svc, timeout=180)
            print("Model Runner is klaar.")

            # 6) Toon een metrics-sample als health-indicator
            metrics_sample = await (
                client.container()
                .from_("curlimages/curl:8.11.1")
                .with_service_binding("runner", svc)
                .with_exec(["/bin/sh", "-lc", f"curl -sS http://runner:{CONTAINER_PORT}/metrics | head -n 10"])
            ).stdout()
            print("Metrics (first lines):\n", metrics_sample)

            # 7) Vraag een stabiel endpoint op (lijst modellen). Kan 503 geven als distribution client ontbreekt
            models_json = await (
                client.container()
                .from_("curlimages/curl:8.11.1")
                .with_service_binding("runner", svc)
                .with_exec(["curl", "-sS", f"http://runner:{CONTAINER_PORT}/models"])
            ).stdout()
            print("Models response:", models_json)
        finally:
            await svc.stop()


if __name__ == "__main__":
    asyncio.run(run())
