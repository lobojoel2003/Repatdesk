# syntax=docker/dockerfile:1.7
# Repatdesk container image. Build arguments stamp the version, build number
# and commit into the image so a running server can always say what it is.

ARG PYTHON_VERSION=3.13

FROM python:${PYTHON_VERSION}-slim AS build
ENV PIP_DISABLE_PIP_VERSION_CHECK=1 PIP_NO_CACHE_DIR=1
WORKDIR /build
COPY requirements.txt .
# Behind a TLS-intercepting proxy, pass its CA with
#   docker build --secret id=ca_bundle,src=/path/to/ca.pem .
RUN --mount=type=secret,id=ca_bundle,required=false \
    if [ -f /run/secrets/ca_bundle ]; then export PIP_CERT=/run/secrets/ca_bundle; fi \
 && python -m venv /opt/venv \
 && /opt/venv/bin/pip install --upgrade pip \
 && /opt/venv/bin/pip install -r requirements.txt

FROM python:${PYTHON_VERSION}-slim AS runtime
ARG VERSION=dev
ARG BUILD_NUMBER=""
ARG GIT_SHA=""
ARG BUILD_DATE=""

LABEL org.opencontainers.image.title="Repatdesk" \
      org.opencontainers.image.description="NAGPRA notices and consultations for tribal offices" \
      org.opencontainers.image.source="https://github.com/lobojoel2003/Repatdesk" \
      org.opencontainers.image.licenses="AGPL-3.0-only" \
      org.opencontainers.image.version="${VERSION}" \
      org.opencontainers.image.revision="${GIT_SHA}" \
      org.opencontainers.image.created="${BUILD_DATE}"

ENV PATH="/opt/venv/bin:$PATH" \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DJANGO_SETTINGS_MODULE=config.settings \
    REPATDESK_DATA_DIR=/data \
    REPATDESK_STATIC_ROOT=/app/staticfiles \
    REPATDESK_BUILD_NUMBER=${BUILD_NUMBER} \
    REPATDESK_GIT_SHA=${GIT_SHA} \
    REPATDESK_BUILD_DATE=${BUILD_DATE}

RUN groupadd --system --gid 10001 repatdesk \
 && useradd --system --uid 10001 --gid repatdesk --home /app --shell /usr/sbin/nologin repatdesk \
 && mkdir -p /data /app \
 && chown repatdesk:repatdesk /data

COPY --from=build /opt/venv /opt/venv
WORKDIR /app
# Code stays owned by root, so the app user can read but not change it.
COPY . .

# Static files are collected at build time; a throwaway key is enough for that.
RUN REPATDESK_SECRET_KEY=collectstatic-only REPATDESK_ENCRYPTION_KEYS="" REPATDESK_DEBUG=0 \
    python manage.py collectstatic --noinput -v0 \
 && chmod +x docker/entrypoint.sh

USER repatdesk
VOLUME ["/data"]
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=4).status == 200 else 1)" || exit 1

ENTRYPOINT ["docker/entrypoint.sh"]
CMD ["web"]
