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
| `worker` | CV extraction, opportunity import, and email tasks. |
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

The sign-in flow uses email and password with server-side rate limiting. The
former arithmetic challenge endpoint and form field are removed. Password
recovery uses Django's configured default mailer; local Compose delivers mail
to Mailpit.

## Feature status

Opportunity discovery, profiles/CV, alerts, and catalogue administration are
implemented. Personalized opportunity matching, saved opportunities, and Ask
MISALA are not yet implemented and are presented as planned features rather
than live capabilities. The homepage catalogue and dashboard summaries read
from API data and show explicit empty states when listings are unavailable.

The local `local_feed` utility is for development walkthroughs only. It must
not be treated as a production opportunity source or enabled in a deployed
environment.
