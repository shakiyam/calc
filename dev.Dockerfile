FROM python:3.15-slim-trixie
WORKDIR /opt/calc
# Sync into the system Python so the tools stay on the default PATH without a venv
ENV UV_PROJECT_ENVIRONMENT=/usr/local
COPY pyproject.toml uv.lock ./
RUN --mount=from=ghcr.io/astral-sh/uv:0.14,source=/uv,target=/bin/uv \
  uv sync --locked --no-cache --no-install-project --extra dev
COPY src ./src
COPY tests ./tests
# Keep the install editable, unlike in Dockerfile, so that calc_dev runs the mounted src/calc instead of a copy in the image
RUN --mount=from=ghcr.io/astral-sh/uv:0.14,source=/uv,target=/bin/uv \
  uv sync --locked --no-cache --extra dev
ARG SOURCE_COMMIT
LABEL org.opencontainers.image.revision=$SOURCE_COMMIT
CMD ["/bin/bash"]
