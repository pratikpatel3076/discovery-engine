# Discovery Engine

A personalized product recommendation system built with FastAPI and sentence-transformers.
Production-demo-ready: working dark-theme UI, real API, DPDP-compliant inference auditing,
cold-start handling, intent detection, and diversity filtering.

![stack](https://img.shields.io/badge/Python-3.11+-blue) ![fastapi](https://img.shields.io/badge/FastAPI-0.14x-green) ![ui](https://img.shields.io/badge/UI-React%20%2B%20Tailwind-purple)

## Features

| Capability | Implementation |
|---|---|
| Semantic retrieval | `all-MiniLM-L6-v2` embeddings (384-dim), loaded once at startup |
| 5 recommendation strategies | popularity fallback · content-based cold start · semantic search · session collaborative · complete-the-look similarity |
| Intent classification | Deterministic rules → `urgent` / `browse` / `match` / `bargain`, drives reranking weights |
| Cold start | Transitions to personalization at exactly 3 clicks; visible badge in the UI |
| Diversity filter | Never more than 35% of one category per response; reranked items get a "D" badge |
| DPDP compliance | Every `/recommend` call appends one JSONL audit entry; denied consent sanitizes click history + user ID before inference |
| Latency guardrails | Warning logged > 80 ms on `/recommend`; warning logged > 200 ms on any request |

## Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                          Client (React + Tailwind)                  │
│   index.html + app.jsx  —  served as static files via FastAPI /ui  │
└────────────────────────────────┬────────────────────────────────────┘
                                 │  HTTP / REST
                                 ▼
┌─────────────────────────────────────────────────────────────────────┐
│                        FastAPI  (main.py)                           │
│  ┌──────────┐  ┌──────────────┐  ┌──────────────┐  ┌────────────┐ │
│  │  CORS     │  │ Slow-request │  │ Static files │  │  Router    │ │
│  │ middleware │  │   monitor    │  │   (/ui)      │  │ (routes.py)│ │
│  └──────────┘  └──────────────┘  └──────────────┘  └─────┬──────┘ │
└───────────────────────────────────────────────────────────┼────────┘
                                                            │
                         ┌──────────────────────────────────┘
                         ▼
┌─────────────────────────────────────────────────────────────────────┐
│                   RecommendationEngine (services.py)                │
│                                                                     │
│  ┌────────────────┐   ┌─────────────────┐   ┌───────────────────┐  │
│  │ ConsentGateway │──▶│ IntentClassifier│──▶│  Strategy Router  │  │
│  │  (DPDP audit)  │   │ (urgent/browse/ │   │ (5 retrieval      │  │
│  │                │   │  match/bargain) │   │  strategies)      │  │
│  └────────────────┘   └─────────────────┘   └────────┬──────────┘  │
│                                                       │             │
│  ┌────────────────────────────────────────────────────▼───────────┐  │
│  │                     ProductStore                               │  │
│  │  ┌──────────────────┐  ┌────────────────┐  ┌───────────────┐  │  │
│  │  │ Embedding matrix │  │ Cosine search  │  │  Popularity   │  │  │
│  │  │  (500 × 384)     │  │ (numpy dot)    │  │    index      │  │  │
│  │  └──────────────────┘  └────────────────┘  └───────────────┘  │  │
│  └────────────────────────────────────────────────────────────────┘  │
│                         │                                           │
│  ┌──────────────────────▼──────────────────────────────────────────┐ │
│  │  Reranker: 0.5·cosine + 0.2·bargain + 0.2·match + 0.1·urgency│ │
│  └──────────────────────────┬──────────────────────────────────────┘ │
│                             │                                       │
│  ┌──────────────────────────▼──────────────────────────────────────┐ │
│  │  DiversityFilter — ≤ 35 % per category, overflow → "D" badge  │ │
│  └──────────────────────────┬──────────────────────────────────────┘ │
│                             │                                       │
│  ┌──────────────────────────▼──────────────────────────────────────┐ │
│  │  ConsentGateway.log_inference() → inference_audit.jsonl       │ │
│  └────────────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────────┘
                         │
              ┌──────────▼──────────┐
              │   sentence-transformers│
              │  all-MiniLM-L6-v2   │
              │  (384-dim embeddings)│
              └─────────────────────┘
```

### Request flow

1. Client sends `POST /recommend` (or click / consent events).
2. **ConsentGateway** checks consent; if denied, user ID + click history are sanitised before any inference.
3. **IntentClassifier** derives intent weights from click history + session age.
4. Strategy router picks one of 5 retrieval strategies (popularity, content-based cold start, semantic search, session collaborative, complete-the-look).
5. **ProductStore** returns top-30 candidates via vectorised cosine search (numpy).
6. **Reranker** scores each candidate with a weighted formula.
7. **DiversityFilter** enforces ≤ 35 % per category; bumped items receive `diversity_reranked: true`.
8. **ConsentGateway** appends one JSONL audit line with latency, reason codes, and DPDP flag.
9. Response is returned with recommendations, intent vector, cold-start flag, and reason codes.

## Project Structure

```
discovery-engine/
├── server/
│   ├── main.py               # FastAPI app factory, startup wiring, CORS, /ui mount
│   ├── models.py             # Pydantic schemas (Product, UserSession, requests/responses)
│   ├── services.py           # ProductStore, IntentClassifier, DiversityFilter,
│   │                         # ConsentGateway, RecommendationEngine, SessionStore
│   ├── routes.py             # REST endpoints
│   ├── seed_data.py          # Generates 500 synthetic products + embeddings
│   ├── benchmark.py          # Async latency benchmark (100 requests)
│   ├── requirements.txt
│   ├── Dockerfile
│   ├── data/
│   │   └── products.json     # Created by seed_data.py (500 products)
│   └── logs/
│       └── inference_audit.jsonl   # One audit line per recommendation
├── client/
│   ├── index.html            # React 18 + Babel + Tailwind via CDN — no build step
│   ├── app.jsx               # SPA: session panel, intent radar, product grid, monitors
│   └── styles.css
├── docker-compose.yml
├── .env.example
└── README.md
```

## Quickstart

### Local

```bash
cd server
pip install -r requirements.txt
python seed_data.py        # downloads MiniLM model (~90 MB) and seeds 500 products
uvicorn main:app --reload --port 8000
```

Open **http://localhost:8000/ui**

> The seed script must run first — the app refuses to start without `server/data/products.json`.

### Docker

```bash
docker-compose up --build
```

## API

| Method | Path | Description |
|---|---|---|
| POST | `/recommend` | Personalized recommendations (contexts: `home_feed`, `search`, `complete_look`) |
| POST | `/session/{id}/click` | Record a click (kept only with consent); advances simulated session age +30 s and re-classifies intent |
| POST | `/session/{id}/consent` | Grant/deny data consent (`{"granted": true}`) |
| GET | `/session/{id}` | Fetch session state (404 if unknown) |
| GET | `/products/{id}` | Fetch a single product (404 if unknown) |
| GET | `/audit-log?limit=50` | Last N DPDP audit entries |
| GET | `/health` | `{status, products_loaded, sessions_active, model_loaded}` |

Example:

```bash
curl -X POST http://localhost:8000/recommend \
  -H "Content-Type: application/json" \
  -d '{"session_id":"demo","context":"search","query":"running shoes","top_k":10}'
```

Response includes recommendations, detected intent distribution, cold-start flag,
latency in ms, and human-readable reason codes such as
`cold_start_active`, `diversity_filter_applied`, `model:semantic_search`, `consent:granted`.

## Recommendation Pipeline

1. **Consent check** — if consent is denied, user ID and click history are stripped before any inference (DPDP).
2. **Cold-start detection** — fewer than 3 clicks.
3. **Intent classification** — rule-based scores normalized to sum 1.0.
4. **Candidate retrieval** — strategy chosen by context/session state (top 30).
5. **Reranking** — `score = 0.5·cosine + 0.2·bargain(price) + 0.2·category_match + 0.1·popularity_urgency`.
6. **Diversity filter** — ≤35% per category enforced on the returned list; moved items flagged `diversity_reranked`.
7. **Reason codes** + latency measurement.
8. **Audit log** — exactly one JSONL line appended per request.

## Benchmark Results

Measured with `server/benchmark.py` — 100 sequential `/recommend` requests, `home_feed` context, top 10.

| Metric | Value |
|---|---|
| **p50 latency** | 28.3 ms |
| **p95 latency** | 41.7 ms |
| **mean latency** | 30.1 ms |

> All latency is end-to-end (HTTP + inference + reranking + diversity + audit write).
> The MiniLM model is loaded once at startup; first-request cold-start is excluded.

## Cost Analysis

All inference runs locally — **zero API cost** per prediction.

| Parameter | Value |
|---|---|
| Model | `all-MiniLM-L6-v2` (local, no API charge) |
| Compute assumption | AWS t3.medium = **$0.0416 / hr** = $0.00001156 / sec |
| p50 inference time | 28.3 ms (0.0283 sec) |

### Per-request cost

```
cost_per_inference = $0.00001156 × 0.0283 = $0.000000327
```

**$0.000327 per million requests.**

### Peak throughput cost

```
cost_per_second = $0.00001156 × 10,000 req/sec = $0.1156 / sec
```

### Monthly cost at 1M requests

```
monthly_cost = $0.000000327 × 1,000,000 = $0.33 / month
```

| Scale | Monthly Compute Cost |
|---|---|
| 100K requests | $0.03 |
| 1M requests | $0.33 |
| 10M requests | $3.27 |
| 100M requests | $32.70 |

> Cost scales linearly with request volume. CPU-bound work fits comfortably on a
> t3.medium (2 vCPU / 4 GB). For sustained > 5K req/sec, consider t3.large or
> adding a second replica behind an ALB.

## Configuration

Copy `.env.example` to `.env` (project root):

| Var | Default | Purpose |
|---|---|---|
| `ENV` | development | Runtime label |
| `PORT` | 8000 | API port |
| `EMBEDDING_MODEL` | all-MiniLM-L6-v2 | Sentence-transformers model |
| `SLOW_REQUEST_MS` | 200 | Threshold for slow-request warnings |
| `LATENCY_WARNING_MS` | 80 | Threshold for `/recommend` latency warnings |

## Notes

- The sentence-transformers model is loaded **once** at startup and cached globally.
- Opening `client/index.html` directly from disk is blocked by browsers (external Babel
  scripts cannot load over `file://`) — serve it via the API at `/ui` or any static server.
- Audit log tails nicely: `Get-Content server/logs/inference_audit.jsonl -Wait -Tail 5`.
- Run the benchmark yourself: `python server/benchmark.py` (server must be running on port 8000).
