# Inference Service

![Python](https://img.shields.io/badge/Python-3.9-3776AB?logo=python)
![RabbitMQ](https://img.shields.io/badge/RabbitMQ-AMQP-FF6600?logo=rabbitmq)
![Docker](https://img.shields.io/badge/Docker-ready-2496ED?logo=docker)
![Async](https://img.shields.io/badge/pattern-Event%20Driven-blueviolet)

Event-driven microservice that processes order events published by the Catalog Service. Consumes messages from RabbitMQ asynchronously and runs the product inference/generation workflow. This service has no synchronous HTTP interface exposed to end-users — it operates entirely through the message queue.

---

## Overview

```
  Catalog Service
       │
       │  AMQP publish → orders queue
       ▼
  RabbitMQ
       │
       │  AMQP consume
       ▼
  Inference Service
       │
       └── process order → simulate generation workflow
```

- Consumes messages from the `orders` RabbitMQ queue
- Processes each order through the inference workflow
- Records each order in the `inference_jobs` table as `processing`, then `completed` or `failed`
- Skips an order that is already completed if RabbitMQ delivers it again
- After each completed order, builds a dummy profile from all of that user's completed orders and saves it in `user_insights` (totals, favorite product, segment)
- Designed as a background worker — decoupled from the request path
- Demonstrates async, event-driven integration patterns in a microservices architecture

---

## Configuration

| Variable | Default | Description |
|----------|---------|-------------|
| `RABBITMQ_HOST` | `localhost` | RabbitMQ hostname or Kubernetes service name |
| `RABBITMQ_PORT` | `5672` | RabbitMQ AMQP port |
| `RABBITMQ_TOPIC` | `orders` | Queue name to consume from |
| `DB_HOST` | `localhost` | PostgreSQL hostname |
| `DB_PORT` | `5432` | PostgreSQL port |
| `DB_NAME` | required | Database name (`inference_db`) |
| `DB_USER` | required | Database user (`inference_service`) |
| `DB_PASSWORD` | required | Database password |

Copy `.env.example` to `.env` and adjust as needed. The service and the migrations load it automatically; variables that are already set take priority.

---

## Database

The service owns the PostgreSQL database `inference_db`. Its tables are managed by [Alembic](https://alembic.sqlalchemy.org/) in `migrations/`. In Kubernetes an init container applies the migrations before the service starts; Docker Compose uses a one-off `inference-migrate` container.

```bash
alembic upgrade head                              # apply migrations
alembic revision --autogenerate -m "add column"   # create one after changing the models
```

During a blue-green or canary rollout the old version keeps running against the migrated database, so a migration must not break the previous release.

## Testing

The tests need PostgreSQL and use their own database, `inference_test`:

```bash
docker run -d --name test-postgres -p 5432:5432 -e POSTGRES_PASSWORD=postgres -e POSTGRES_DB=inference_test postgres:16-alpine
pip install -r requirements.txt
pytest tests/ -v
```

---

## Local Development

### Prerequisites

- Python 3.9+
- RabbitMQ instance (local or Docker)

### Run with Python

```bash
# Create virtual environment
python -m venv .venv

# Activate
source .venv/bin/activate          # Linux/macOS
.venv\Scripts\activate             # Windows

# Install dependencies
pip install -r requirements.txt

# Start RabbitMQ (if not already running)
docker run -d --name rabbitmq \
  -p 5672:5672 -p 15672:15672 \
  rabbitmq:management-alpine

# Create the table (needs PostgreSQL and the DB_* variables)
alembic upgrade head

# Start the service
python main.py
```

The service will connect to RabbitMQ and begin listening on the configured queue.

### Run with Docker Compose (recommended)

Run alongside all other services:

```bash
cd ../../infra-repository/docker
docker compose up -d
```

### Run with Docker (standalone)

```bash
docker build -t hamzausmani021/inference-service:dev .

docker run \
  -e RABBITMQ_HOST=host.docker.internal \
  -e RABBITMQ_PORT=5672 \
  -e RABBITMQ_TOPIC=orders \
  -e DB_HOST=host.docker.internal \
  -e DB_NAME=inference_db \
  -e DB_USER=inference_service \
  -e DB_PASSWORD=<password> \
  hamzausmani021/inference-service:dev
```

---

## Project Structure

```
inference-service/
├── main.py                          # Service entrypoint — starts the consumer loop
├── messaging_service.py             # High-level messaging abstraction
├── rabbitmq_message_adapter.py      # pika-based RabbitMQ consumer/publisher adapter
├── database.py                      # SQLAlchemy engine and session factory
├── models.py                        # Database tables
├── repositories.py                  # All database queries
├── insights.py                      # Dummy inference: order history to user profile
├── migrations/                      # Alembic migrations
├── config.py                        # Pydantic settings — reads from env
├── requirements.txt                 # Python dependencies (pika, pydantic-settings)
├── Dockerfile                       # python:3.9-slim base
├── .dockerignore                    # Build context exclusions
└── .ver                             # Version file — drives Docker image tag in CI
```

### Key Components

**`rabbitmq_message_adapter.py`** — Low-level adapter wrapping the pika library:
- Establishes and maintains the AMQP connection
- Declares the queue (idempotent)
- Handles acknowledgement (ack/nack) after processing
- Reconnect logic on connection loss

**`messaging_service.py`** — Higher-level orchestration:
- Wires the adapter to the processing callback
- Provides a clean interface for `main.py`

**`main.py`** — Entry point:
- Initializes configuration
- Starts the blocking consumer loop

---

## Kubernetes Deployment

Deployed via the `inference-service` Helm chart in [charts-repository](../../charts-repository/inference-service/). Key runtime characteristics:

- **No Ingress / HTTPRoute:** This service has no external HTTP surface — excluded from gateway routing
- **Internal only:** Communicates exclusively via RabbitMQ
- **Rollout strategy:** Blue-Green (default) — configurable to Canary
- **Traffic routing:** `trafficMode: virtualservice` in production
- **RabbitMQ connection:** Uses `RABBITMQ_HOST=rabbitmq` (Kubernetes service name)

---

## Roadmap

- [ ] Dead-letter queue (DLQ) for failed message processing
- [ ] Message retry with exponential backoff
- [ ] Prometheus metrics (messages consumed, processing latency, error rate)
- [ ] Integration with a real inference model (e.g., via an ML API)
- [ ] Output publishing — write results back to a results queue or database
- [ ] Horizontal scaling — multiple consumer replicas with competing consumer pattern
