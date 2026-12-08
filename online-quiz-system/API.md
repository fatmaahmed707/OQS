# REST API

Base path `/api`. JSON in/out. Errors always look like `{"error": "message"}`.
Auth = Flask session cookie set by `/login` or `/register` (send `credentials: same-origin`). Common errors:
`400` invalid/missing input or non-JSON body - `401` not logged in - `403` wrong role - `404` unknown or not-visible resource - `409` conflict - `503` database unavailable - `500` unexpected.

## Authentication
| Method & URL | Auth | Request | Success | Errors |
|---|---|---|---|---|
| POST `/register` | none | `{username,email,password}` (username 3-50 `[A-Za-z0-9_.-]`; password >=8 with letter+digit) | 201 `{user}` + logged in; role always `student` | 400, 409 duplicate username/email |
| POST `/login` | none | `{username, password}` (username may be the email) | 200 `{user}` | 400 missing, 401 invalid credentials |
| POST `/logout` | none | - | 200 `{message}` | - |
| GET `/me` | any user | - | 200 `{user:{id,username,email,role,created_at}}` | 401 |

## Student APIs (any logged-in user; submit is student-only)
| Method & URL | Notes | Success | Errors |
|---|---|---|---|
| GET `/quizzes` | active quizzes only | 200 `{quizzes:[{id,title,description,question_count,...}]}` | 401 |
| GET `/quizzes/<id>` | questions and choices **without** `is_correct` | 200 `{quiz:{..., questions:[{id,question_text,question_order,choices:[{id,choice_text}]}]}}` | 401, 404 (missing or inactive) |
| POST `/quizzes/<id>/submit` | body `{"answers":[{"question_id":int,"choice_id":int}]}`; unanswered questions count as incorrect; empty list rejected; duplicates, foreign questions/choices rejected | 201 `{attempt:{id,quiz_id,quiz_title,score,total_questions,correct_answers,incorrect_answers,submitted_at,review:[...]}}` | 400, 401, 403 (admin), 404 |
| GET `/my-results` | own attempts, newest first | 200 `{results:[attempt...]}` | 401 |
| GET `/my-results/<attempt_id>` *(extra)* | own attempt with per-question review | 200 `{attempt}` | 401, 404 (also for other users' attempts) |

## Administrator APIs (role `admin` required: 401 anonymous, 403 student)
| Method & URL | Request | Success | Errors |
|---|---|---|---|
| GET `/admin/quizzes` *(extra)* | - | 200 `{quizzes:[{..., question_count, attempt_count}]}` incl. inactive | |
| GET `/admin/quizzes/<id>` *(extra)* | - | 200 `{quiz:{..., questions:[...with is_correct]}}` | 404 |
| POST `/admin/quizzes` | `{title, description?, is_active?}` | 201 `{quiz}` | 400 |
| PUT `/admin/quizzes/<id>` | any of `title, description, is_active` | 200 `{quiz}` | 400, 404 |
| DELETE `/admin/quizzes/<id>` | - | 200 `{message}`; cascades questions/choices/attempts/answers | 404 |
| POST `/admin/quizzes/<id>/questions` | `{question_text, choices:[{choice_text,is_correct}] (2-6, exactly one correct), question_order?}` | 201 `{question}` | 400, 404 |
| PUT `/admin/questions/<id>` | any of `question_text, question_order, choices` (choices are replaced as a set) | 200 `{question}` | 400, 404 |
| DELETE `/admin/questions/<id>` | - | 200 `{message}` | 404 |
| GET `/admin/results[?quiz_id=N]` | - | 200 `{results:[attempt + user_id, username]}` | |
| GET `/admin/quizzes/<id>/results` | - | 200 `{quiz, summary:{attempts,average_score,highest_score,lowest_score}, results}` | 404 |

## Operations
| GET `/health` | liveness, no DB | 200 `{status:"ok"}` |
|---|---|---|
| GET `/ready` | readiness, runs `SELECT 1` | 200 `{status:"ready",database:"up"}` or 503 |
