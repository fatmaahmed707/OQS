# Test plan, commands and results

**Rule used in this document:** PASS = actually executed and passed in the build sandbox. NOT RUN = prepared but never executed. Nothing NOT RUN may be treated as passed.

## Environment limits of the build sandbox
Available: Python 3.12, Flask 3.1, Node, Chromium (Playwright), PyYAML. **Missing: SQLAlchemy, pytest, psycopg2, PostgreSQL, Docker, Kubernetes/Minikube, Nginx, a VM, network access.**
Consequence: the real backend (SQLAlchemy + PostgreSQL) was **never started** here.

## Test commands
| Suite | Command | Needs |
|---|---|---|
| Pure logic (grading, validation) | `cd backend && PYTHONPATH=. python -m unittest tests.test_grading tests.test_validation -v` | Python only |
| API + DB + models + config | `cd backend && python -m pytest -v` | PostgreSQL test DB `quiz_test`, `pip install -r requirements-dev.txt` |
| Browser (18 frontend checks) | `BASE_URL=... python tests/frontend/test_frontend_e2e.py` | any running stack + Playwright |
| Syntax | `python -m py_compile ...; node --check frontend/js/*.js` | - |

## Results actually obtained (sandbox)
| ID | Check | Expected | Actual | Status |
|---|---|---|---|---|
| U1 | `test_grading.py` - 12 cases: all correct, all wrong, 2/3 = 66.67, unanswered, empty, invalid choice, choice of other question, question of other quiz, duplicate question, non-integer ids, empty quiz | all pass | 12/12 | **PASS** |
| U2 | `test_validation.py` - 9 cases: registration, quiz and question payload rules | all pass | 9/9 | **PASS** |
| S1 | `py_compile` on backend, database and test modules | no errors | none | **PASS** |
| S2 | `node --check` on 5 JS files | no errors | none | **PASS** |
| S3 | YAML syntax of `docker-compose.yml` and 5 k8s files (PyYAML); Deployment has `replicas: 2` | parses | parses (syntax only, NOT schema/kubectl validation) | **PASS** (syntax only) |
| S4 | `sh -n scripts/entrypoint.sh` | ok | ok | **PASS** |
| F1-F18 | Playwright/Chromium against **`tests/frontend/mock_api.py`** (in-memory MOCK reusing the real grading/validation code): login/register pages, invalid login error, registration validation, dashboard, quiz list/details, taking a quiz, 66.67% result, history, no `is_correct` in quiz API, admin dashboard, create/edit/delete quiz, add question, unauthenticated + student redirected from admin pages, admin results | all pass | 18/18 | **PASS - frontend logic only; real backend not involved** |

## Prepared but NOT RUN
| Area | Test (file) | Cases | Status |
|---|---|---|---|
| Backend API | `test_auth_api.py` (register/login/logout/me, duplicates, hashing, deleted-user session, health/ready) | 11 | **NOT RUN** (needs SQLAlchemy + PostgreSQL) |
| Backend API | `test_student_api.py` (visibility, no answer leak, grading 100/0/66.67, partial submit, invalid ids, duplicates, privacy, empty quiz, admin forbidden, rollback atomicity) | 21 | **NOT RUN** |
| Backend API | `test_admin_api.py` (RBAC matrix on 10 endpoints x anonymous/student, quiz CRUD, question CRUD, cascade delete, results + summary) | 26 | **NOT RUN** |
| Database | `test_models_db.py` (tables, unique, role CHECK, FK, relationships, timestamps) | 7 | **NOT RUN** |
| Config | `test_config.py` (DB_HOST from env, password escaping, required vars) | 6 | **NOT RUN** (imports SQLAlchemy) |
| DB persistence | survives backend restart / PostgreSQL restart / `docker compose down && up` / Pod deletion | - | **NOT RUN** |
| Docker | image builds, containers healthy, login/submit, volume persistence, logs, network inspect | - | **NOT RUN** |
| Kubernetes | manifests apply, 2 replicas, self-healing, `kubectl scale ... --replicas=4`, function after scaling | - | **NOT RUN** |
| VM | apt/PostgreSQL/systemd/Nginx steps, `nginx -t`, access from host | - | **NOT RUN** |
| Hybrid | remote PostgreSQL access, Pods -> VM DB, rows in VM DB, Pod deletion keeps data | - | **NOT RUN** |
| Real-backend browser run | `test_frontend_e2e.py` against the Docker/K8s URL | 18 | **NOT RUN** |

Because the real backend was never executed, **expect to find bugs on first run**. Suggested first step: `cd backend && python -m pytest -x -v`, fix, then rerun the browser suite against `docker compose up`.

## Issues / limitations
* SQL behaviour (cascades, `SET NULL`, advisory lock, `Session.get(options=...)`) is unverified.
* Interpretation of requested cases: *duplicate submissions* = same question twice in one payload is rejected (400); retaking a quiz is allowed and creates a new attempt. *Missing questions* = unanswered questions count as incorrect (stored with NULL choice); a fully empty submission is rejected.
* The mock API is not evidence about the backend; it only shows the JavaScript works against the documented contract.

## Manual checklist for the demonstration (fill in on your machine)
| # | Step | Expected | Actual | Pass/Fail |
|---|---|---|---|---|
| M1 | `docker compose up -d --build`, open :8080 | login page | | |
| M2 | Register new student | lands on dashboard | | |
| M3 | Take "Introduction to Networking", 2 of 3 right | 66.67 %, 2 correct, 1 incorrect | | |
| M4 | `docker compose down && up -d`, log in | attempt still in history | | |
| M5 | Admin creates quiz + question | visible to student | | |
| M6 | Student opens `/admin.html` | redirected to dashboard | | |
| M7 | K8s: delete a Pod | replacement Pod Running | | |
| M8 | K8s: scale to 4 | 4 Pods Ready | | |
| M9 | Hybrid: submit quiz, SQL on VM shows row | row present | | |
| M10 | Hybrid: delete Pods, log in | history intact | | |
