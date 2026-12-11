# MISALA

MISALA helps people discover opportunities, prepare a professional profile
and CV, and receive email alerts. It is a Kamate Group Ltd product.

## Current features

- Public opportunity catalogue with search, category and location filters.
- Email-based registration, sign-in, password recovery, and role-based access.
- Private profile and CV editor, upload review, preview, and download.
- Admin-managed opportunity listings, source registry, and moderation queue.
- Category and location preferences for daily email digests.
- Responsive public homepage and collapsible account/admin dashboards.

Personalized matching, saved opportunities, and Ask MISALA are planned but not
currently available. The homepage and dashboards identify these as upcoming
features; they do not display fabricated match scores or platform statistics.

## Stack and layout

- **Frontend:** React 19, React Router, Vite, and CSS; nginx serves the build.
- **Backend:** Django, Django REST Framework, PostgreSQL, and Celery.
- **Local services:** Redis for Celery, Mailpit for email testing.
- **Main code:** `frontend/src/` and `backend/apps/` (accounts, opportunities,
  profiles, alerts, and core).

Uploaded CV contents are stored in the database, not exposed through a public
media URL. Local Docker uses the persistent `stage12_pgdata` PostgreSQL volume.

## Run locally with Docker Compose

Requires Docker and the Docker Compose plugin. Create a root `.env` file with
two locally generated values:

```dotenv
SECRET_KEY=<random string of at least 50 characters>
LOCAL_DB_PASSWORD=<random database password>
```

For example, generate candidate values with `openssl rand -base64 48`; do not
commit `.env` or use development credentials in a deployed environment.

```bash
docker compose up -d --build
```

Open [http://localhost:8014](http://localhost:8014). The local Mailpit inbox is
at [http://localhost:8025](http://localhost:8025). The database and uploaded
CVs survive container rebuilds and `docker compose down`; avoid `docker compose
down -v` unless you intend to delete the local database volume.

Useful commands:

```bash
docker compose ps
docker compose logs -f backend worker scheduler
docker compose exec backend python manage.py check
docker compose exec backend python manage.py test
docker compose exec backend python manage.py createsuperuser
docker compose up -d --build
```

To develop the frontend with Vite, install the packages in `frontend/` and run
`npm run dev`. The Compose frontend image runs `npm run build`.

## Important routes

- `/` — public homepage.
- `/opportunities` and `/opportunities/:id` — public catalogue and details.
- `/register`, `/sign-in`, `/forgot-password` — account flows.
- `/dashboard` — user workspace; `/manage` — catalogue administration.
- `/profile` and `/alerts` — CV/profile and email-alert preferences.

Local-only utilities, including the synthetic RSS feed used for walkthroughs,
are intended for development and must not be enabled for production.
