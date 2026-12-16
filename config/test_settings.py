"""Settings for the test suite."""

import os
import tempfile

os.environ.setdefault("REPATDESK_TESTING", "1")
os.environ.setdefault("REPATDESK_SECRET_KEY", "test-only-secret-key-0123456789-abcdefghijklmnop")

from config.settings import *

PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
REPATDESK_DOCUMENT_DIR = tempfile.mkdtemp(prefix="repatdesk-test-docs-")
STATIC_ROOT = tempfile.mkdtemp(prefix="repatdesk-test-static-")
REPATDESK_FR_API_URL = "https://fr.test/api/v1"
ALLOWED_HOSTS = ["testserver", "localhost"]
SESSION_COOKIE_SECURE = False
CSRF_COOKIE_SECURE = False
LOGGING["root"]["level"] = "WARNING"
LOGGING["loggers"]["repatdesk"]["level"] = "WARNING"
EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
