FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    NICK_WEB_DIR=/app/web

WORKDIR /app

COPY pyproject.toml README.md ./
COPY src ./src
COPY web ./web

RUN pip install --no-cache-dir .

EXPOSE 3000

CMD ["sh", "-c", "uvicorn nick_ai.webapp:app --host 0.0.0.0 --port ${PORT:-3000}"]
