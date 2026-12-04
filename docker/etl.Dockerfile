# syntax=docker/dockerfile:1
FROM python:3.12.16-slim AS builder
COPY docker/requirements/etl.txt /tmp/requirements.txt
RUN pip install --no-cache-dir --prefix=/install -r /tmp/requirements.txt

FROM python:3.12.16-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
RUN groupadd --gid 10001 app && useradd --uid 10001 --gid app --create-home app
COPY --from=builder /install /usr/local
WORKDIR /app
COPY data_pipeline data_pipeline
COPY database database
COPY starter starter
USER 10001:10001
CMD ["python", "-m", "data_pipeline.scheduler"]
