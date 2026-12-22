import os
import certifi
import dj_database_url

os.environ["NEXORA_DEBUG"] = "0"

from .settings import *

DEBUG = False

# Cloud hostname supplied by Render
RENDER_HOST = os.environ["RENDER_EXTERNAL_HOSTNAME"]

ALLOWED_HOSTS = [RENDER_HOST]

CSRF_TRUSTED_ORIGINS = [
    f"https://{RENDER_HOST}"
]

# Neon PostgreSQL database
DATABASES = {
    "default": dj_database_url.parse(
        os.environ["DATABASE_URL"],
        conn_max_age=0
    )
}

# Secure connection using trusted certificates
DATABASES["default"].setdefault("OPTIONS", {}).update({
    "sslmode": "verify-full",
    "sslrootcert": certifi.where()
})

# Serve CSS, JavaScript and other static files
MIDDLEWARE = [
    MIDDLEWARE[0],
    "whitenoise.middleware.WhiteNoiseMiddleware",
    *MIDDLEWARE[1:]
]

STORAGES = {
    "default": {
        "BACKEND":
        "django.core.files.storage.FileSystemStorage"
    },
    "staticfiles": {
        "BACKEND":
        "whitenoise.storage.CompressedStaticFilesStorage"
    }
}

# HTTPS security
SECURE_PROXY_SSL_HEADER = (
    "HTTP_X_FORWARDED_PROTO", "https"
)

SECURE_SSL_REDIRECT = True
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_HSTS_SECONDS = 3600