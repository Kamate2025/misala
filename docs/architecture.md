# MISALA architecture

## Application

The React single-page application is served by nginx. Client-side routes in
`frontend/src/App.jsx` separate the public site, account flows, protected user
workspace, and staff-only catalogue management. The same dashboard shell is
used for account and admin routes; the public navigation and footer are hidden
inside authenticated workspaces.

The Django API is session-authenticated and uses PostgreSQL. Local apps are:

| App | Responsibility |
| --- | --- |
| `accounts` | Email identity, registration, password sign-in/reset, and request throttling. |
| `opportunities` | Public catalogue, categories, source registry, imports, and moderation. |
| `profiles` | Private profile revisions and CV upload/review/download. |
| `matching` | Local semantic embeddings, eligibility evaluation, versioned match runs, evidence retrieval, explanations, and feedback. |
| `alerts` | Email-alert preferences, daily digests, and unsubscribe flow. |
| `core` | Health and homepage metadata endpoints. |

Uploaded CV bytes are stored in the `Document` database model. They are served
only by an authenticated owner-checked endpoint; Django does not expose a
public media route. Confirmed document data is kept separately from the active
profile until the owner reviews and accepts extracted fields.

## Runtime topology

The root `docker-compose.yml` defines:

| Service | Role |
| --- | --- |
| `frontend` | nginx static app and reverse proxy; available at `127.0.0.1:8014`. |
| `backend` | Django/Gunicorn API; private to the Compose network. |
| `db` | PostgreSQL 17 with persistent named volume `stage12_pgdata`. |
| `redis` | Celery broker. |
| `worker` | CV extraction and local matching, opportunity import, and email tasks. |
| `scheduler` | Periodic Celery tasks for imports, CV processing, and digests. |
| `mail` | Mailpit SMTP and local inbox at `127.0.0.1:8025`. |

The backend and worker share Django configuration and connect to PostgreSQL and
Redis. nginx proxies API, admin, and Django static requests to the backend.
Migrations run when the backend container starts. Keep the PostgreSQL volume
when rebuilding or restarting; `docker compose down -v` removes local data.

## Public and protected routes

The public catalogue and opportunity detail routes do not require an account.
Registration, sign-in, password reset, and account data use `/api/auth/`.
Profile, CV, and alert APIs require an authenticated session. Catalogue
management APIs require the catalogue-management permission; frontend route
guards complement, but do not replace, backend authorization.
The `/api/matches/` and match-explanation APIs are authenticated and query
results only through the signed-in user's profile and current published
opportunities. CV bytes never enter the embedding pipeline.

The sign-in flow uses email and password with server-side rate limiting. The
former arithmetic challenge endpoint and form field are removed. Password
recovery uses Django's configured default mailer; local Compose delivers mail
to Mailpit.

## Feature status

Opportunity discovery, profiles/CV, alerts, catalogue administration, and
personalized opportunity matching are implemented. The matching worker uses
the local `BAAI/bge-small-en-v1.5` model to compare professional profile text
with opportunity text. Its vectors and per-opportunity evidence chunks are
stored as JSON in PostgreSQL; pgvector is not required. Public opportunity
content is chunked by source section, retrieved locally, and cited in
deterministic explanation templates. No external LLM or embedding API is used.

Eligibility is kept separate from relevance. Explicit requirements that cannot
be established from profile data remain unknown, and a stated failure is not
overridden by semantic similarity. Relevance weights are configurable through
`MISALA_MATCH_SCORE_WEIGHTS`; missing factors are omitted and remaining
weights are normalized. Match runs are keyed by profile revision and a digest
of current public listings, matching algorithm, embedding model, and scoring
weights, then calculated asynchronously with Celery. Explanations are generated
locally from retrieved evidence when requested.

Saved opportunities and conversational Ask MISALA are still planned. The
homepage catalogue and dashboard summaries read API data and show explicit
empty states when listings are unavailable.

The `local_feed` and `local_matching_demo` utilities are for development
walkthroughs only. The latter creates visibly marked test listings and must
not be run against production.
