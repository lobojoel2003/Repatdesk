"""Django settings for Repatdesk.

Every deployment-specific value is read from the environment so the same
image runs on any tribe's own server. See ``.env.example`` and
``docs/configuration.md`` for the full list.
"""

from __future__ import annotations

import os
from pathlib import Path

import dj_database_url
from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent


def env(name: str, default: str | None = None) -> str | None:
    value = os.environ.get(name)
    return value if value not in (None, "") else default


def env_bool(name: str, default: bool = False) -> bool:
    value = os.environ.get(name)
    if value is None or value == "":
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def env_int(name: str, default: int) -> int:
    value = os.environ.get(name)
    return int(value) if value not in (None, "") else default


def env_list(name: str, default: str = "") -> list[str]:
    return [item.strip() for item in (env(name, default) or "").split(",") if item.strip()]


DEBUG = env_bool("REPATDESK_DEBUG", False)
REPATDESK_TESTING = env_bool("REPATDESK_TESTING", False)

SECRET_KEY = env("REPATDESK_SECRET_KEY")
if not SECRET_KEY:
    if DEBUG or REPATDESK_TESTING:
        SECRET_KEY = "dev-only-insecure-secret-key-do-not-use-in-production"
    else:
        raise ImproperlyConfigured("REPATDESK_SECRET_KEY must be set when REPATDESK_DEBUG is off.")

ALLOWED_HOSTS = env_list("REPATDESK_ALLOWED_HOSTS", "localhost,127.0.0.1")
CSRF_TRUSTED_ORIGINS = env_list("REPATDESK_CSRF_TRUSTED_ORIGINS")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.postgres",
    "django.contrib.humanize",
    "repatdesk.core",
    "repatdesk.notices",
    "repatdesk.cases",
    "repatdesk.letters",
    "repatdesk.feeds",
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
    "repatdesk.core.middleware.AuditContextMiddleware",
    "repatdesk.core.middleware.SecurityHeadersMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "repatdesk.core.context_processors.repatdesk",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

DATABASES = {
    "default": dj_database_url.parse(
        env("DATABASE_URL", "postgres://repatdesk:repatdesk@localhost:5432/repatdesk"),
        conn_max_age=env_int("REPATDESK_DB_CONN_MAX_AGE", 60),
        conn_health_checks=True,
    )
}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
        "OPTIONS": {"min_length": 12},
    },
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LOGIN_URL = "login"
LOGIN_REDIRECT_URL = "core:dashboard"
LOGOUT_REDIRECT_URL = "login"

LANGUAGE_CODE = "en-us"
TIME_ZONE = env("REPATDESK_TIME_ZONE", "America/Denver")
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = Path(env("REPATDESK_STATIC_ROOT", str(BASE_DIR / "staticfiles")))
STATICFILES_DIRS = [BASE_DIR / "static"]
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {
        "BACKEND": (
            "django.contrib.staticfiles.storage.StaticFilesStorage"
            if DEBUG or REPATDESK_TESTING
            else "whitenoise.storage.CompressedManifestStaticFilesStorage"
        )
    },
}

# Uploaded documents are encrypted before they touch disk and are never served
# directly by the web server: there is deliberately no MEDIA_URL route.
MEDIA_ROOT = Path(env("REPATDESK_DATA_DIR", str(BASE_DIR / "data")))
REPATDESK_DOCUMENT_DIR = MEDIA_ROOT / "documents"
REPATDESK_MAX_UPLOAD_MB = env_int("REPATDESK_MAX_UPLOAD_MB", 50)
DATA_UPLOAD_MAX_MEMORY_SIZE = 10 * 1024 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = 10 * 1024 * 1024

# Comma separated Fernet keys. The first key encrypts; all keys decrypt, which
# allows rotation with ``manage.py rotate_encryption_keys``.
REPATDESK_ENCRYPTION_KEYS = env_list("REPATDESK_ENCRYPTION_KEYS")

# Federal Register public API (no key required).
REPATDESK_FR_API_URL = env("REPATDESK_FR_API_URL", "https://www.federalregister.gov/api/v1")
REPATDESK_FR_AGENCY = env("REPATDESK_FR_AGENCY", "national-park-service")
REPATDESK_FR_TIMEOUT = env_int("REPATDESK_FR_TIMEOUT", 30)
REPATDESK_FR_INITIAL_LOOKBACK_DAYS = env_int("REPATDESK_FR_INITIAL_LOOKBACK_DAYS", 365)
REPATDESK_FR_FETCH_FULL_TEXT = env_bool("REPATDESK_FR_FETCH_FULL_TEXT", True)
REPATDESK_SYNC_HOUR = env_int("REPATDESK_SYNC_HOUR", 6)
REPATDESK_USER_AGENT = env(
    "REPATDESK_USER_AGENT", "Repatdesk (+https://github.com/lobojoel2003/Repatdesk)"
)

# Optional daily email digest. It only ever contains case reference codes,
# institution names and dates, never case notes or cultural information.
REPATDESK_DIGEST_ENABLED = env_bool("REPATDESK_DIGEST_ENABLED", False)
REPATDESK_DIGEST_DAYS = env_int("REPATDESK_DIGEST_DAYS", 14)
EMAIL_BACKEND = env("REPATDESK_EMAIL_BACKEND", "django.core.mail.backends.console.EmailBackend")
EMAIL_HOST = env("REPATDESK_EMAIL_HOST", "localhost")
EMAIL_PORT = env_int("REPATDESK_EMAIL_PORT", 587)
EMAIL_HOST_USER = env("REPATDESK_EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = env("REPATDESK_EMAIL_HOST_PASSWORD", "")
EMAIL_USE_TLS = env_bool("REPATDESK_EMAIL_USE_TLS", True)
DEFAULT_FROM_EMAIL = env("REPATDESK_DEFAULT_FROM_EMAIL", "repatdesk@localhost")

# Security. Defaults are strict; relax only behind a trusted TLS proxy.
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_AGE = env_int("REPATDESK_SESSION_AGE", 60 * 60 * 10)
SESSION_EXPIRE_AT_BROWSER_CLOSE = True
CSRF_COOKIE_HTTPONLY = True
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
X_FRAME_OPTIONS = "DENY"
SESSION_COOKIE_SECURE = env_bool("REPATDESK_SECURE_COOKIES", not DEBUG)
CSRF_COOKIE_SECURE = SESSION_COOKIE_SECURE
SECURE_SSL_REDIRECT = env_bool("REPATDESK_SSL_REDIRECT", False)
SECURE_HSTS_SECONDS = env_int("REPATDESK_HSTS_SECONDS", 0)
SECURE_HSTS_INCLUDE_SUBDOMAINS = env_bool("REPATDESK_HSTS_INCLUDE_SUBDOMAINS", False)
SECURE_HSTS_PRELOAD = env_bool("REPATDESK_HSTS_PRELOAD", False)
if env_bool("REPATDESK_BEHIND_PROXY", False):
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    USE_X_FORWARDED_HOST = True

LOG_LEVEL = env("REPATDESK_LOG_LEVEL", "INFO")
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "plain": {"format": "%(asctime)s %(levelname)s %(name)s %(message)s"},
    },
    "handlers": {
        "console": {"class": "logging.StreamHandler", "formatter": "plain"},
    },
    "root": {"handlers": ["console"], "level": LOG_LEVEL},
    "loggers": {
        "django.db.backends": {"level": "WARNING"},
        "repatdesk": {"level": LOG_LEVEL, "propagate": True},
    },
}
