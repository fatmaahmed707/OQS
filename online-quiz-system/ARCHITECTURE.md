# Architecture

## Components
1. **Frontend** - static HTML/CSS/JS in `frontend/`. Talks only to `/api` with `fetch`.
2. **Backend** - Flask app factory (`backend/app`). Blueprints: `auth_routes`, `student`, `admin`, `health`. Pure logic lives in
   `services/grading.py` and `services/validation.py` (no I/O, unit-tested). `db.py` owns the engine/scoped session; `auth/` holds the session decorators.
3. **Database** - PostgreSQL. Schema is created by `database/seed.py` (`Base.metadata.create_all`) under an advisory lock.

```mermaid
flowchart LR
  B[Browser] -- HTTP/JSON --> N[Nginx or Flask static]
  N -- /api --> G[gunicorn + Flask]
  G -- SQLAlchemy --> P[(PostgreSQL)]
```

## Quiz submission flow
```mermaid
sequenceDiagram
  participant S as Student browser
  participant A as Flask API
  participant D as PostgreSQL
  S->>A: POST /api/quizzes/7/submit {answers}
  A->>D: load questions + choices (with is_correct)
  A->>A: validate + grade (grade_submission)
  A->>D: BEGIN; INSERT attempt; INSERT answers; COMMIT
  A-->>S: 201 {score, correct, incorrect, review}
```

## Database design
```mermaid
erDiagram
  users ||--o{ quizzes : created_by
  users ||--o{ quiz_attempts : takes
  quizzes ||--o{ questions : has
  questions ||--o{ choices : has
  quizzes ||--o{ quiz_attempts : "attempted as"
  quiz_attempts ||--o{ submitted_answers : contains
  questions ||--o{ submitted_answers : answered
  choices ||--o{ submitted_answers : selected
```
Constraints: unique `username`/`email`; `role IN ('student','admin')`; unique `(attempt_id, question_id)`;
`ON DELETE CASCADE` from quiz -> questions -> choices and quiz/user -> attempts -> answers; `quizzes.created_by` and
`submitted_answers.selected_choice_id` use `SET NULL`.

## Deployment architectures
```mermaid
flowchart TB
  subgraph VM[1 VM]
    n1[Nginx] --> g1[gunicorn] --> p1[(PostgreSQL)]
  end
  subgraph DK[2 Docker network quiz-net]
    a2[quiz-app] --> d2[(quiz-db + volume)]
  end
  subgraph K8[3 Kubernetes]
    s3[Service quiz-app] --> a3[2..4 Pods] --> d3[Service quiz-db -> Pod + PVC]
  end
  subgraph HY[4 Hybrid]
    s4[Service quiz-app] --> a4[Pods in Minikube] -- TCP 5432 --> p4[(PostgreSQL on VM)]
  end
```
Configuration contract: the only thing that changes between stages is `DB_HOST` (and credentials). Sessions are stateless signed cookies, so replicas need no sticky sessions.
