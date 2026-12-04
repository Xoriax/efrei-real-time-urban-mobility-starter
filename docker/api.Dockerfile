# syntax=docker/dockerfile:1
FROM python:3.12.16-slim AS builder
COPY docker/requirements/api.txt /tmp/requirements.txt
RUN pip install --no-cache-dir --prefix=/install -r /tmp/requirements.txt

FROM python:3.12.16-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
RUN groupadd --gid 10001 app && useradd --uid 10001 --gid app --create-home app
COPY --from=builder /install /usr/local
WORKDIR /app
COPY backend backend
COPY data_pipeline data_pipeline
COPY starter starter
USER 10001:10001
EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=5s --start-period=20s \
  CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://localhost:8000/api/health/live', timeout=4)"]
CMD ["uvicorn", "backend.main:create", "--factory", "--host", "0.0.0.0", "--port", "8000"]
