# Admin Web — FastAPI + PostgreSQL + Redis
FROM python:3.11-slim

WORKDIR /app

RUN apt-get update && apt-get install -y \
    libpq-dev gcc \
    && rm -rf /var/lib/apt/lists/*

COPY admin_web/backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY admin_web/backend/ .

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--reload"]
