# API FastAPI + moteur agent_metre + Tesseract (français et anglais) pour les plans scannés.
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONUTF8=1 \
    PIP_NO_CACHE_DIR=1 \
    METRE_STOCKAGE_DIR=/app/data/fichiers

RUN apt-get update \
 && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-fra tesseract-ocr-eng libglib2.0-0 \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY agent_metre ./agent_metre
COPY app ./app
COPY migrations ./migrations
COPY alembic.ini .

RUN useradd --create-home --uid 1000 metre && mkdir -p /app/data/fichiers && chown -R metre /app/data
USER metre
VOLUME ["/app/data"]
EXPOSE 8000

# Un seul processus : la file d'analyses (threads) et les annulations vivent dans ce processus.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips", "*"]
