# Online Quiz System - Cloud Computing deployment workload
[![Architecture diagram of fatmaahmed707/oqs](https://gitdiagram.com/fatmaahmed707/oqs/diagram.png)](https://gitdiagram.com/fatmaahmed707/oqs?utm_source=readme&utm_medium=picture)

A deliberately small three-component application (static frontend, Flask REST API, PostgreSQL) used as the
**workload** for comparing four deployment approaches: **VM, Docker, Kubernetes, Hybrid (DB on VM + app in Kubernetes)**.

> **Verification status (read first):** the sandbox this was built in had no PostgreSQL, SQLAlchemy, Docker, Kubernetes
> or network access. Only the checks listed as PASS in [TESTING.md](TESTING.md) were executed. The DB-backed pytest suite,
> Docker, Kubernetes, VM and Hybrid stages are **prepared but NOT yet executed**. Run them on your machines and record results in TESTING.md.

## 1. Overview and 2. Objectives
Provide one portable application that (a) works identically in every environment, (b) is configured only through
environment variables, (c) keeps all state in PostgreSQL, so deployments can be compared fairly.

## 3. Features
Students: register, log in/out, dashboard, browse active quizzes, take multiple-choice quizzes (one answer per question,
navigate freely), backend-graded result with review, attempt history with timestamps.
Administrators: create/edit/delete quizzes, add/edit/delete questions and choices, mark the correct choice, hide quizzes,
view all attempts and per-quiz summaries.

## 4. Technology stack
HTML5/CSS3/vanilla JS (Fetch API) - Python 3.12, Flask 3, SQLAlchemy 2 ORM, gunicorn - PostgreSQL 16 -
Docker/Compose, Kubernetes (Minikube), Nginx (VM). Multi-arch: `python:3.12-slim`, `postgres:16-alpine` and
`psycopg2-binary` all ship arm64 + amd64 builds (Apple M1 compatible).

## 5-6. Architecture and communication
`Browser -> HTTP/JSON -> Flask (gunicorn) -> SQLAlchemy -> PostgreSQL`. The browser never talks to the database.
Flask also serves `frontend/` (Docker/Kubernetes); on the VM, Nginx serves it and proxies `/api/`. Because the frontend calls a
relative `/api`, no CORS is needed (optional `CORS_ORIGINS` exists for split-origin setups). Sessions are signed cookies,
so any number of replicas work with the same `SECRET_KEY`. Details and diagrams: [ARCHITECTURE.md](ARCHITECTURE.md).

## 7. Database schema
`users`, `quizzes`, `questions`, `choices`, `quiz_attempts`, `submitted_answers` (see ARCHITECTURE.md for the ER diagram).
FKs cascade on delete; passwords are hashed (werkzeug scrypt); `role` is constrained to `student|admin`.

## 8. Folder structure
```
backend/app/{__init__,config,db,models,errors,serializers}.py  routes/ services/ auth/   backend/tests/   backend/run.py
frontend/*.html  css/  js/            database/{seed,wait_for_db}.py     scripts/entrypoint.sh
nginx/nginx.conf  vm/quiz-app.service  k8s/{configmap,secret.example,postgres,deployment,service}.yaml  k8s/hybrid/
tests/frontend/{test_frontend_e2e,mock_api}.py
Dockerfile  docker-compose.yml  .env.example  .gitignore  .dockerignore
README.md TESTING.md DEPLOYMENT.md ARCHITECTURE.md API.md MEASUREMENTS.md
```
Page notes: `admin-quiz.html` serves both *Create quiz* (no `?id`) and *Edit quiz* (`?id=N`); `results.html` is the attempt history;
`admin-results.html` is student results management. `init.sql` is not needed: `database/seed.py` creates the schema.

## 9. Prerequisites
Python 3.12, PostgreSQL 14+ (16 recommended), Docker Desktop (for Docker/K8s), Minikube + kubectl, an Ubuntu VM (22.04/24.04).

## 10-12. Local installation, environment, initialisation
```bash
cp .env.example .env            # edit values; generate SECRET_KEY: python3 -c "import secrets; print(secrets.token_hex(32))"
python3 -m venv .venv && source .venv/bin/activate
pip install -r backend/requirements-dev.txt
# create the DB once (psql as a superuser):  CREATE USER quizuser WITH PASSWORD '...'; CREATE DATABASE quizdb OWNER quizuser;
set -a; source .env; set +a      # export variables into the shell
python database/seed.py          # creates tables, admin, sample quizzes (idempotent)
```
Variables: `DB_HOST DB_PORT DB_NAME DB_USER DB_PASSWORD SECRET_KEY FLASK_ENV` (+ `ADMIN_*`, `SEED_*`, `LOG_LEVEL`, `SESSION_COOKIE_SECURE`, `CORS_ORIGINS`).
If PostgreSQL is down the app logs `Database not reachable ...` and `/api/ready` returns 503; API calls return 503 JSON.

## 13. Credentials
There are **no hard-coded passwords**. The admin account is `ADMIN_USERNAME` (default `admin`) with `ADMIN_PASSWORD` from your `.env`;
the sample student is `student1` with `SEED_STUDENT_PASSWORD`. Seeding never overwrites an existing account.

## 14. Run
```bash
cd backend && python run.py            # http://localhost:8000   (development)
```
## 15. Automated tests
```bash
# create an empty test DB first:  CREATE DATABASE quiz_test OWNER quizuser;
export TEST_DB_PASSWORD='...'          # TEST_DB_HOST/PORT/USER/NAME optional
cd backend && python -m pytest -v      # 65 DB-backed + 6 config cases; tables are dropped/created in quiz_test ONLY
PYTHONPATH=. python -m unittest tests.test_grading tests.test_validation   # DB-free logic tests
# browser tests against any running stack:
pip install playwright && playwright install chromium
BASE_URL=http://localhost:8080 ADMIN_PASSWORD=... STUDENT_PASSWORD=... python tests/frontend/test_frontend_e2e.py
```
## 16-19. Deployment
Complete, ordered instructions for all four stages are in **[DEPLOYMENT.md](DEPLOYMENT.md)**. Quick start (Docker):
`cp .env.example .env && docker compose up -d --build` then open http://localhost:8080.
Measuring and comparing the stages: **[MEASUREMENTS.md](MEASUREMENTS.md)**.

## 20. Troubleshooting
| Symptom | Likely cause / fix |
|---|---|
| `SECRET_KEY is not set` on start | export variables (`set -a; source .env; set +a`) or fix compose `env_file` |
| `Database not reachable ... connection refused` | wrong `DB_HOST`/port, PostgreSQL stopped, or `listen_addresses`/`pg_hba.conf` not configured (Hybrid) |
| `password authentication failed` | `DB_USER/DB_PASSWORD` differ from the DB role; with Docker the password is fixed at first volume init - `docker compose down -v` to reset |
| `ADMIN_PASSWORD must be set` | seed runs on an empty DB and has no admin password |
| Pod `CrashLoopBackOff` | `kubectl logs deploy/quiz-app`; usually DB host/secret. `ErrImageNeverPull` = image not loaded into Minikube |
| 401 after login on HTTPS | `SESSION_COOKIE_SECURE=true` requires HTTPS end-to-end |
| Nginx 502 | gunicorn not running: `sudo systemctl status quiz-app` |

## 21. API
See [API.md](API.md).

## 22. Security notes
Scrypt password hashing; role never accepted from clients; every admin route guarded server-side; correct answers never sent before
submission; grading only on the server inside one DB transaction; HttpOnly + SameSite=Lax session cookies (this also blocks cross-site
form POSTs, and all writes require a JSON body); ORM parameterised queries; the frontend builds DOM with `textContent` (no `innerHTML`);
secrets only via environment/Secret; non-root container user; login failures use one generic message.

## 23. Known limitations
No login rate-limiting, e-mail verification or password reset; one correct answer per question; no HTTPS termination in this repo;
sessions last until the browser closes; editing a question's choices detaches old submitted answers (history rows stay, selected choice becomes NULL);
deleting a quiz deletes its attempts; no DB migrations tool (schema created with `create_all`); **nothing has been run against real PostgreSQL yet** (see TESTING.md).
