FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/ /app/
COPY data/ /data/
ENV ISRIP_SEED_DIR=/data/seed ISRIP_SNAPSHOT_DIR=/snapshots
EXPOSE 8000
# Seeding is idempotent: safe on every start.
CMD ["sh", "-c", "python -m app.seed.loader && uvicorn app.main:app --host 0.0.0.0 --port 8000"]
