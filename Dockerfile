FROM python:3.13-slim

WORKDIR /app

COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

COPY pyproject.toml ./
COPY src ./src
COPY config ./config
COPY data ./data
COPY README.md ./

RUN uv sync --no-dev

RUN mkdir -p logs traces reports

ENTRYPOINT ["uv", "run", "salesops-agent"]
CMD ["--help"]
