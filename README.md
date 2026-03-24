# CDR Platform

Telco CDR (Call Detail Record) processing platform built with **Django 5**, **Celery**, **Redis**, and **Django Channels**.

## Features

| Feature | Implementation |
|---|---|
| CDR ingest (single + bulk CSV) | DRF ViewSet + `MultiPartParser` |
| Async processing pipeline | Celery tasks with per-queue routing |
| Fraud detection | Rule-based scoring service (pluggable ML) |
| Dead-letter queue | `send_to_dlq` task after max retries |
| Aggregation reports | Celery Beat periodic tasks |
| Real-time alerts | Django Channels WebSocket (`ws://host/ws/alerts/`) |
| Flower monitoring | `http://localhost:5555` |
| Admin panel | Full Django Admin with reprocess action |

## Architecture

```
Ingest → Redis (Celery broker) → Worker
             │
             ├─ process_cdr   (queue: cdrs)
             │      ├─ FraudDetectionService
             │      └─ evaluate_thresholds  (queue: alerts)
             │              └─ Channels group_send → WS clients
             │
             ├─ aggregate_stats  (queue: aggregations, scheduled)
             │
             └─ send_to_dlq  (queue: dlq, on max retries)
```

## Quickstart

```bash
# 1. Clone and configure
cp .env.example .env

# 2. Start all services
docker compose up --build

# 3. Run migrations and create superuser
docker compose exec web python manage.py migrate
docker compose exec web python manage.py createsuperuser

# 4. Seed demo data (500 CDRs with fraud patterns)
docker compose exec web python manage.py seed_cdrs --count 500
```

## API Endpoints

### CDRs — `/api/cdrs/`

| Method | Path | Description |
|---|---|---|
| `POST` | `/api/cdrs/` | Ingest single CDR |
| `GET` | `/api/cdrs/` | List with filters (`status`, `call_type`, `caller_number`) |
| `GET` | `/api/cdrs/{id}/` | CDR detail |
| `POST` | `/api/cdrs/bulk/` | Bulk CSV upload |
| `POST` | `/api/cdrs/{id}/reprocess/` | Manual retry |
| `GET` | `/api/cdrs/dlq/` | Dead-letter queue |

### Reports — `/api/reports/`

| Method | Path | Description |
|---|---|---|
| `GET` | `/api/reports/` | Aggregation reports |
| `GET` | `/api/reports/summary/` | Global totals |

### Alerts — `/api/alerts/`

| Method | Path | Description |
|---|---|---|
| `GET` | `/api/alerts/` | All alerts |
| `GET` | `/api/alerts/active/` | Unresolved alerts |
| `POST` | `/api/alerts/{id}/resolve/` | Mark resolved |

### WebSocket

```
ws://localhost:8000/ws/alerts/
```

Message format (server → client):
```json
{
  "type": "alert.message",
  "id": 42,
  "alert_type": "FRAUD",
  "severity": "CRITICAL",
  "caller_number": "666123456",
  "message": "Fraud detected (score=0.92)",
  "created_at": "2025-01-15T10:30:00Z"
}
```

## Celery Queues

| Queue | Purpose |
|---|---|
| `cdrs` | CDR ingest and processing |
| `aggregations` | Periodic report computation |
| `alerts` | Threshold evaluation and WS broadcast |
| `dlq` | Dead-letter handler — failed CDRs after max retries |

## Running Tests

```bash
docker compose exec web pytest apps/ -v
```

## Tech Stack

- **Django 5** + **Django REST Framework**
- **Celery 5** + **django-celery-beat** + **django-celery-results**
- **Redis 7** — broker + channel layer cache
- **Django Channels 4** + **daphne** — WebSocket ASGI server
- **PostgreSQL 16** — primary store
- **Flower** — Celery task monitoring UI
