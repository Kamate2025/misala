import os
import json
import math
from pathlib import Path
from urllib.parse import urlsplit

from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent
SECRET_KEY = os.environ["SECRET_KEY"]
if len(SECRET_KEY) < 50:
    raise ImproperlyConfigured("Supply a randomly generated SECRET_KEY of at least 50 characters.")

PUBLIC_ORIGIN = os.getenv("PUBLIC_ORIGIN", "https://misala.kamategroup.online").rstrip("/")
origin = urlsplit(PUBLIC_ORIGIN)
local = origin.hostname in {"localhost", "127.0.0.1"}
if not origin.hostname or origin.path or origin.query or origin.fragment or origin.username or (
    origin.scheme != "https" and not (local and origin.scheme == "http")
):
    raise ImproperlyConfigured("PUBLIC_ORIGIN must be an HTTPS origin or a loopback HTTP origin.")
DEBUG = local and os.getenv("DJANGO_DEBUG", "").lower() == "true"
ALLOWED_HOSTS = ["localhost", "127.0.0.1"] if local else [origin.hostname]
CSRF_TRUSTED_ORIGINS = [PUBLIC_ORIGIN]
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SESSION_COOKIE_SECURE = CSRF_COOKIE_SECURE = origin.scheme == "https"
SECURE_SSL_REDIRECT = not local
SECURE_REFERRER_POLICY = "same-origin"

INSTALLED_APPS = [
    "django.contrib.admin", "django.contrib.auth", "django.contrib.contenttypes",
    "django.contrib.sessions", "django.contrib.messages", "django.contrib.staticfiles",
    "rest_framework", "apps.core", "apps.accounts", "apps.opportunities", "apps.profiles", "apps.matching", "apps.alerts",
]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]
ROOT_URLCONF = "config.urls"
TEMPLATES = [{
    "BACKEND": "django.template.backends.django.DjangoTemplates",
    "DIRS": [], "APP_DIRS": True,
    "OPTIONS": {"context_processors": [
        "django.template.context_processors.request",
        "django.contrib.auth.context_processors.auth",
        "django.contrib.messages.context_processors.messages",
    ]},
}]
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"
DATABASES = {"default": {
    "ENGINE": "django.db.backends.postgresql",
    "NAME": os.environ["DB_NAME"], "USER": os.environ["DB_USER"],
    "PASSWORD": os.environ["DB_PASSWORD"], "HOST": os.environ["DB_HOST"],
    "PORT": os.getenv("DB_PORT", "5432"),
}}
AUTH_USER_MODEL = "accounts.User"
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation." + validator}
    for validator in (
        "UserAttributeSimilarityValidator", "MinimumLengthValidator",
        "CommonPasswordValidator", "NumericPasswordValidator",
    )
]
PASSWORD_RESET_TIMEOUT = 3600
MAILERS = {"default": {
    "BACKEND": "django.core.mail.backends.smtp.EmailBackend",
    "OPTIONS": {
        "host": os.getenv("EMAIL_HOST", "localhost"),
        "port": int(os.getenv("EMAIL_PORT", "587")),
        "username": os.getenv("EMAIL_HOST_USER", ""),
        "password": os.getenv("EMAIL_HOST_PASSWORD", ""),
        "use_tls": os.getenv("EMAIL_USE_TLS", "true").lower() == "true",
        "use_ssl": os.getenv("EMAIL_USE_SSL", "false").lower() == "true",
        "timeout": 10,
    },
}}
CSRF_FAILURE_VIEW = "apps.accounts.views.csrf_failure"
DEFAULT_FROM_EMAIL = os.getenv("DEFAULT_FROM_EMAIL", "MISALA <noreply@misala.kamategroup.online>")
LANGUAGE_CODE = "en-us"
TIME_ZONE = "Africa/Kampala"
USE_I18N = USE_TZ = True
STATIC_URL = "/django-static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
}
MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": ["rest_framework.authentication.SessionAuthentication"],
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
}

CELERY_BROKER_URL = os.getenv("CELERY_BROKER_URL", "redis://localhost:6379/0")
CELERY_TASK_IGNORE_RESULT = True
CELERY_ACCEPT_CONTENT = ["json"]
CELERY_WORKER_PREFETCH_MULTIPLIER = 1
CELERY_TIMEZONE = TIME_ZONE
MISALA_LOCAL_TOOLS = local and os.getenv("MISALA_LOCAL_TOOLS") == "yes"
MATCH_EMBEDDING_MODEL = "BAAI/bge-small-en-v1.5"


def match_score_weights():
    default = {
        "skills": 25,
        "education": 15,
        "experience": 15,
        "semantic": 25,
        "location": 10,
        "interests": 10,
    }
    configured = os.getenv("MISALA_MATCH_SCORE_WEIGHTS")
    if not configured:
        return default
    try:
        weights = json.loads(configured)
    except json.JSONDecodeError as exc:
        raise ImproperlyConfigured("MISALA_MATCH_SCORE_WEIGHTS must be a JSON object.") from exc
    if (
        not isinstance(weights, dict)
        or set(weights) != set(default)
        or any(
            isinstance(value, bool) or not isinstance(value, (int, float))
            or not math.isfinite(value) or value < 0
            for value in weights.values()
        )
        or not sum(weights.values())
    ):
        raise ImproperlyConfigured("MISALA_MATCH_SCORE_WEIGHTS must define non-negative weights for all matching factors.")
    return weights


MATCH_SCORE_WEIGHTS = match_score_weights()
CELERY_BEAT_SCHEDULE = {
    "process-cvs": {"task": "apps.profiles.tasks.dispatch_documents", "schedule": 10.0},
    "schedule-opportunity-imports": {"task": "apps.opportunities.tasks.schedule_sources", "schedule": 1800.0},
    "dispatch-opportunity-imports": {"task": "apps.opportunities.tasks.dispatch_imports", "schedule": 20.0},
    "dispatch-alert-digests": {"task": "apps.alerts.tasks.dispatch_digests", "schedule": 60.0},
}
