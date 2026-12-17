<p align="center">
  <img src="./assets/brand/logo.png" alt="WatchDog Logo" width="460" />
</p>

<h1 align="center">WatchDog</h1>

<p align="center">
  <strong>Website &amp; API Availability, Performance, and Incident Monitoring Platform</strong>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Stage-M0%20Foundation-0f766e?style=flat-square" alt="Stage: M0 Foundation" />
  <img src="https://img.shields.io/badge/Python-3.14-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python 3.14" />
  <img src="https://img.shields.io/badge/FastAPI-0.168-009688?style=flat-square&logo=fastapi&logoColor=white" alt="FastAPI" />
  <img src="https://img.shields.io/badge/React-19-149ECA?style=flat-square&logo=react&logoColor=white" alt="React 19" />
  <img src="https://img.shields.io/badge/PostgreSQL-18-336791?style=flat-square&logo=postgresql&logoColor=white" alt="PostgreSQL 18" />
  <img src="https://img.shields.io/badge/License-Pending%20Selection-64748b?style=flat-square" alt="License Pending Selection" />
</p>

---

> **Project Status:** **M0 — Planning & Foundation.** The architecture, database schema, security model, CI pipeline, and Docker topology are defined below before implementing application code in **M1–M7**. No unimplemented runtime feature is claimed as complete yet.

## Vision

**WatchDog** is an open, Docker-portable monitoring platform for publicly accessible websites and HTTP/HTTPS APIs. It is designed to demonstrate practical backend engineering: asynchronous probe isolation, SSRF defense, normalized PostgreSQL time-series storage, false-positive-resistant incident detection, and a clean operational dashboard.

---

## Planned Modules

| Module | Planned Capabilities | Target |
|---|---|---|
| **Command Center** | Operational/degraded/down counts, overall availability, latency trends, recent activity | `M3`–`M4` |
| **HTTP/HTTPS Monitors** | `GET`/`HEAD`/`POST`, custom encrypted headers, status/keyword/JSON assertions, redirect tracking | `M1`–`M2` |
| **Monitoring Engine** | DNS/TCP/TLS/TTFB/total timing, failure & recovery confirmation, Celery + Redis queue | `M2`–`M3` |
| **Incident Management** | Automated incidents, severity, timeline events, acknowledgement, downtime tracking | `M3` |
| **Analytics** | Real SQL `24h`/`7d`/`30d`/`90d` uptime, avg/P50/P95/P99 latency, MTTD & MTTR | `M4` |
| **Alert Center** | Down, recovery, latency, and TLS-expiry rules with cooldowns (in-app & SMTP email) | `M4` |
| **Network Intelligence** | DNS records, resolved IPs, TLS validity/issuer/expiry, redirect chains, deterministic rules | `M5` |
| **Public Status Pages** | Public slugs, service grouping, uptime history, incident timeline, maintenance notices | `M6` |
| **Simulation Lab** | Safe `200`/`404`/`500`/`503`/slow/timeout/outage/recovery scenarios isolated from real metrics | `M6` |

---

## Architecture

WatchDog uses a **unified modular monolith (`backend/`)** where the FastAPI API, scheduler, and Celery workers share one codebase while running in separate processes so slow external endpoints never block API requests. See [ARCHITECTURE.md](./ARCHITECTURE.md) for the database ER diagram, incident state machine, API contract, and security design.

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

- **Frontend:** React `19.3.x`, TypeScript `~6.0.x`, Vite `8.4.x`, React Router `8.x`, TanStack Query `5.108.x`, Tailwind CSS `4.3.x`, shadcn/ui, Recharts `3.11.x`
- **Backend & Worker:** Python `3.14.x`, FastAPI `0.168.x`, Pydantic `2.14.x`, SQLAlchemy `2.1.x`, Alembic `1.20.x`, Psycopg 3 (`3.3.x`), Celery `5.7.x`, HTTPX `0.29.x`, `dnspython` `2.9.x`, `cryptography` `51.0.x`
- **Data & Broker:** PostgreSQL `18.x`, Redis `8.2.x`
- **Testing & Quality:** Pytest `9.2.x`, Vitest `5.1.x`, React Testing Library `16.3.x`, Playwright `1.66.x`, Ruff, MyPy, ESLint `10.17.x`, Prettier
- **Infrastructure:** Docker, Docker Compose, GitHub Actions ([ci.yml](./.github/workflows/ci.yml)), Caddy `2.11.x` / Nginx `1.30.x`

---

## Repository Structure

```text
watchdog/
├── .github/workflows/ci.yml    # Unified CI workflow (backend, frontend, docker)
├── assets/brand/logo.png       # WatchDog primary brand logo
├── infrastructure/docker/      # Reverse proxy config (Caddyfile)
├── frontend/                   # React + Vite SPA (Planned: M1+)
├── backend/                    # FastAPI API, models, Alembic, scheduler & Celery (Planned: M1+)
├── docker-compose.yml          # Local Postgres 18, Redis 8 & full app stack
├── .env.example                # Environment variable template
├── ARCHITECTURE.md             # System, DB ER, API, security & hosting design
└── README.md                   # Project overview
```

---

## Security

WatchDog monitors only publicly accessible, authorized HTTP/HTTPS endpoints ([ARCHITECTURE.md](./ARCHITECTURE.md#4-security--ssrf-protection)):
- **SSRF & DNS Rebinding:** Restricts schemes to `http`/`https`, resolves DNS prior to TCP connect, blocks loopback/private/link-local (`169.254.169.254`)/CGNAT/IPv6-mapped ranges, pins sockets to the validated IP (preserving `Host` and TLS SNI), revalidates redirects manually, strips sensitive headers cross-origin, and caps responses at `1 MiB`.
- **Auth & Secrets:** Argon2id password hashing (`pwdlib`), 15-minute JWTs, `HttpOnly` refresh cookies, SHA-256 hashed API keys, Fernet-encrypted monitor headers, and Redis rate limiting.

---

## Local Setup (Planned for M1–M2)

> `backend/` and `frontend/` will be implemented starting in **M1**. Currently, PostgreSQL 18 and Redis 8 can be started via [docker-compose.yml](./docker-compose.yml).

```bash
git clone https://github.com/neyamulhasan/watchdog.git
cd watchdog
cp .env.example .env

# Available now (M0): start PostgreSQL 18 and Redis 8
docker compose up -d postgres redis

# Planned (M1–M2): start full stack (API, scheduler, Celery worker, frontend)
docker compose --profile full up --build
```

---

## Portfolio Demo & Deployment Strategy

WatchDog stays **Docker-portable** while supporting a **$0/month public portfolio demo** so interviewers can explore dashboards, add monitors, and trigger live checks without complicated registration:
- **Free Portfolio Stack:** Cloudflare Pages (frontend) + Render/Koyeb Free (FastAPI API) + Neon/Supabase Free (PostgreSQL) + Upstash Free (Redis).
- **Demo Mode (`DEMO_MODE=true`):** One-click guest login (`POST /api/v1/auth/demo`) + on-demand check triggers (`POST /api/v1/monitors/{id}/trigger`).
- **Free-Tier Caveats:** Free PaaS backends sleep after ~15m inactivity (~30–50s cold start), free Redis quotas restrict continuous `5s`–`10s` polling, and no lifetime free hosting is assumed. See [ARCHITECTURE.md](./ARCHITECTURE.md#5-key-technical-decisions--free-tier-hosting) for the Cloudflare Workers + D1 trade-off evaluation.

---

## Roadmap

- **M0 (In Progress):** Minimal project foundation, architecture, schema, security model, CI & Docker skeleton.
- **M1:** Auth (+ Demo Mode), monitor CRUD, initial Alembic migrations, base React UI.
- **M2:** Scheduler, Celery + Redis monitoring workers, HTTPX probes, SSRF validation.
- **M3:** Incident management, failure/recovery confirmation, timelines, flapping detection.
- **M4:** Uptime/latency analytics, charts, alert rules, in-app & SMTP email alerts.
- **M5:** Network Intelligence (DNS, TLS cert expiry, redirect chains).
- **M6:** Simulation Lab & public status pages.
- **M7:** Security/load testing, Playwright E2E suite, production Docker readiness.

---

## Workflow & License

- **Git Workflow:** Trunk-based development on `main` using short-lived branches (`feature/*`, `fix/*`, `docs/*`), Conventional Commits, pull requests, and Semantic Versioning.
- **License:** Pending owner selection (MIT vs. Apache-2.0).
