FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY pyproject.toml ./
COPY src ./src
RUN pip install --no-cache-dir .
COPY config ./config
ENV PORT=8080
CMD exec uvicorn agente_salao.app:app --host 0.0.0.0 --port ${PORT}
