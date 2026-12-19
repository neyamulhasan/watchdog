<p align="center">
  <img src="./assets/brand/logo.png" alt="WatchDog Logo" width="460" />
</p>

<h1 align="center">WatchDog</h1>

<p align="center">
  <strong>Website &amp; API Availability, Performance, and Incident Monitoring Platform</strong>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Release-1.0.0%20(M0--M7)-0f766e?style=flat-square" alt="Release: 1.0.0 (M0-M7)" />
  <img src="https://img.shields.io/badge/Python-3.14-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python 3.14" />
  <img src="https://img.shields.io/badge/FastAPI-0.168-009688?style=flat-square&logo=fastapi&logoColor=white" alt="FastAPI" />
  <img src="https://img.shields.io/badge/React-19-149ECA?style=flat-square&logo=react&logoColor=white" alt="React 19" />
  <img src="https://img.shields.io/badge/PostgreSQL-18-336791?style=flat-square&logo=postgresql&logoColor=white" alt="PostgreSQL 18" />
  <img src="https://img.shields.io/badge/License-Pending%20Selection-64748b?style=flat-square" alt="License Pending Selection" />
</p>

---

## Overview & Vision

**WatchDog** is an open, Docker-portable website and HTTP/HTTPS API monitoring platform built to demonstrate production-grade backend engineering: asynchronous probe isolation, IP-pinned SSRF defense, normalized PostgreSQL time-series storage, false-positive-resistant incident detection, deterministic network intelligence, and a clean charcoal operational UI.

It answers six core operational questions:
1. Is a publicly accessible website or API currently operational, degraded, or down?
2. How fast does it respond across DNS resolution, TCP connect, TLS handshake, TTFB, and total transfer?
3. When a check fails, is it a transient blip or a confirmed outage?
4. How long did the incident last, and what happened during investigation and recovery?
5. Are DNS records, expiring TLS certificates, or redirect chains impacting reliability?
6. What are the real uptime and P50/P95/P99 latency trends over 24h, 7d, 30d, and 90d?

---

## Implemented Modules (M0–M7)

| Module | Capabilities | Status |
|---|---|---|
| **Command Center** | Operational/degraded/down counts, 24h availability, avg latency, Recharts trend, recent incidents | Implemented |
| **HTTP/HTTPS Monitors** | `GET`/`HEAD`/`POST`/etc., encrypted custom headers, status/keyword/JSON assertions, pause/resume, manual trigger | Implemented |
| **Monitoring Engine** | IP-pinned `httpcore` probe, DNS/TCP/TLS/TTFB/total timing, Celery + Redis queue, `SKIP LOCKED` scheduler | Implemented |
| **Incident Management** | Confirmation/recovery thresholds, single-open-incident partial index, flapping detection, timeline & notes | Implemented |
| **Analytics** | Real SQL-backed `24h`/`7d`/`30d`/`90d` uptime, avg/P50/P95/P99 latency, MTTD & MTTR, Recharts charts | Implemented |
| **Alert Center** | Down, recovery, latency, and TLS-expiry rules with cooldowns (in-app & SMTP email) | Implemented |
| **Network Intelligence** | DNS (`A`/`AAAA`/`CNAME`), resolved IP, TLS validity/issuer/expiry, redirect chains, deterministic findings | Implemented |
| **Public Status Pages** | Publishable `/status/:slug`, grouped services, 30d uptime, maintenance notices, stripped private details | Implemented |
| **Simulation Lab** | Safe `200`/`404`/`500`/`503`/slow/timeout/outage/recovery scenarios isolated from real analytics | Implemented |
| **Production Hardening** | Structured JSON logging with secret redaction, security headers, 90-day retention task, Playwright E2E spec | Implemented |

---

## Architecture

WatchDog uses a **unified modular monolith (`backend/`)** where the FastAPI API, scheduler, and Celery workers share one codebase while running in separate processes so slow external endpoints never block API requests. See [ARCHITECTURE.md](./ARCHITECTURE.md) for the database ER diagram, incident state machine, API surface, and security design.

```mermaid
flowchart LR
    User["User / Interviewer"] -->|"HTTPS"| SPA["React + Vite SPA"]
    SPA -->|"/api/v1/*"| API["FastAPI Backend (backend/app/api)"]

    API <-->|"SQLAlchemy + psycopg 3"| PG[("PostgreSQL 18")]
    API -->|"Rate Limit / Enqueue"| Redis[("Redis 8")]

    Scheduler["Scheduler (app.worker.scheduler)"] -->|"Claim due monitors (SKIP LOCKED)"| PG
    Scheduler -->|"Dispatch task"| Redis

    Redis -->|"Consume tasks"| Worker["Celery Workers (app.worker.tasks)"]
    Worker -->|"Save checks & incidents"| PG
    Worker -->|"SSRF-safe HTTP/DNS/TLS"| Targets["Public Websites & APIs"]
```

---

## Technology Stack

- **Frontend:** React `19.3.x`, TypeScript `~6.0.x`, Vite `8.4.x`, React Router `7.x`, TanStack Query `5.108.x`, Tailwind CSS `4.3.x`, Recharts `3.11.x`
- **Backend & Worker:** Python `3.14.x`, FastAPI `0.168.x`, Pydantic `2.14.x`, SQLAlchemy `2.1.x`, Alembic `1.20.x`, Psycopg 3 (`3.3.x`), Celery `5.7.x`, HTTPX `0.29.x`, `dnspython` `2.9.x`, `cryptography` `51.0.x`
- **Data & Broker:** PostgreSQL `18.x`, Redis `8.2.x`
- **Testing & Quality:** Pytest `9.2.x`, Vitest `5.1.x`, React Testing Library `16.3.x`, Playwright `1.66.x`, Ruff, MyPy, ESLint `10.17.x`, Prettier
- **Infrastructure:** Docker, Docker Compose, GitHub Actions ([ci.yml](./.github/workflows/ci.yml)), Caddy `2.11.x` / Nginx `1.30.x`

---

## Repository Structure

```text
watchdog/
├── .github/workflows/ci.yml          # Unified CI workflow (backend, frontend, docker)
├── assets/brand/logo.png             # WatchDog primary brand logo
├── infrastructure/docker/            # Caddyfile and Nginx reverse proxy configs
├── backend/
│   ├── app/                          # FastAPI API, models, repositories, services, security, worker
│   ├── migrations/                   # Alembic schema migrations (0001..0005)
│   ├── tests/                        # Pytest suite
│   ├── Dockerfile
│   └── pyproject.toml
├── frontend/
│   ├── src/                          # React + TypeScript pages, components, API client
│   ├── tests/                        # Vitest unit/component tests & Playwright E2E spec
│   ├── Dockerfile / Dockerfile.prod
│   └── package.json
├── docker-compose.yml                # Local Postgres 18, Redis 8, API, scheduler, worker & frontend
├── .env.example                      # Environment variable template
├── ARCHITECTURE.md                   # System, DB ER, API, security & hosting design
└── README.md                         # Project overview
```

---

## Security

WatchDog monitors only publicly accessible, authorized HTTP/HTTPS endpoints ([ARCHITECTURE.md](./ARCHITECTURE.md#4-security--ssrf-protection)):
- **SSRF & DNS Rebinding:** Restricts schemes to `http`/`https`, resolves DNS prior to TCP connect, blocks loopback/private/link-local (`169.254.169.254`)/CGNAT/IPv6-mapped ranges, pins TCP sockets to the validated IP (preserving `Host` and TLS SNI), revalidates redirects manually, strips sensitive headers cross-origin, and caps responses at `1 MiB`.
- **Auth & Secret Hygiene:** Argon2id password hashing (`pwdlib`), 15-minute JWTs in memory, rotating `HttpOnly` refresh cookies, SHA-256 hashed API keys, Fernet-encrypted monitor headers, secret-redacted JSON logs, and Redis rate limiting.

---

## Local Setup & Testing

### Docker Compose (Recommended)
```bash
git clone https://github.com/neyamulhasan/watchdog.git
cd watchdog
cp .env.example .env

docker compose --profile full up --build
```

### Manual Development
```bash
# Backend (PostgreSQL + Redis running)
cd backend
python3 -m venv .venv
./.venv/bin/pip install -e ".[dev]"
./.venv/bin/alembic upgrade head
./.venv/bin/uvicorn app.main:app --reload

# Frontend
cd frontend
npm ci
npm run dev
```

### Running Checks & Tests
```bash
# Backend
./backend/.venv/bin/ruff check backend
./backend/.venv/bin/mypy backend/app
./backend/.venv/bin/pytest backend/tests -v

# Frontend
cd frontend
npm run lint
npm run typecheck
npm test -- --run
npm run build
```

---

## Portfolio Demo & Deployment Strategy

WatchDog stays **Docker-portable** while supporting a **$0/month public portfolio demo** so interviewers can explore dashboards, add monitors, and trigger live checks without complicated registration:
- **Free Portfolio Stack:** Cloudflare Pages (frontend) + Render/Koyeb Free (FastAPI API) + Neon/Supabase Free (PostgreSQL) + Upstash Free (Redis).
- **Demo Mode (`DEMO_MODE=true`):** One-click guest login (`POST /api/v1/auth/demo`) + on-demand check triggers (`POST /api/v1/monitors/{id}/trigger`) + Simulation Lab (`/simulation`).
- **Free-Tier Caveats:** Free PaaS backends sleep after ~15m inactivity (~30–50s cold start), free Redis quotas restrict continuous `5s`–`10s` polling, and no lifetime free hosting is assumed. See [ARCHITECTURE.md](./ARCHITECTURE.md#5-key-technical-decisions--free-tier-hosting).

---

## License

**Status:** Pending owner selection (MIT vs. Apache-2.0).
