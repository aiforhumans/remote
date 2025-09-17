# Dagger + Docker Model Runner (Python)

Dit voorbeeld laat zien hoe je met Dagger (Python SDK) de Docker Model Runner bouwt en draait als container, en vervolgens een eenvoudige health-check/inference-call uitvoert.

## Vereisten

- Python 3.10+
- Docker of een andere OCI-runtime
- Dagger CLI (wordt automatisch door de Python SDK beheerd, maar we hebben `./dagger/bin/dagger` ook lokaal)

## Wat doet het script?

- Bouwt de Model Runner Docker image vanuit de lokale `model-runner/` map
- Start de container met poortmapping (`8080`) en gemounte `models/` directory
 - Wacht tot de service klaar is en toont een metrics-sample; daarna doet het een voorbeeldrequest

## Snel starten

```bash
# 1) Activeer een virtualenv (optioneel, maar aangeraden)
python -m venv .venv
. .venv/bin/activate

# 2) Installeer dependencies
pip install -U pip
pip install -e ./example

# 3) Run het voorbeeld
python example/main.py
```

> Tip: De eerste run kan iets langer duren doordat de Dagger engine en basisimages opgehaald worden.

## Opruimen

Dagger beheert containers en cache; de container wordt door de pipeline beëindigd. Wil je lokaal opgeruimde artifacts, verwijder de map `.dagger` en eventuele images/volumes via Docker.

## Debug & bekende nuances

- Het endpoint `/metrics` is de beste health-indicator; het script pollt hierop met een sidecar curl binnen het Dagger netwerk.
- Een call naar `/models` kan `503 Service Unavailable` of de tekst "model distribution service unavailable" geven wanneer er geen model distribution backend geconfigureerd is. Dit is verwacht gedrag in een standalone omgeving zonder Docker Desktop-integratie.
- Gebruik voor functionele paden de endpoints uit `model-runner/README.md`, zoals `POST /engines/llama.cpp/v1/chat/completions` (vereist een gepulled model via `/models/create`).
