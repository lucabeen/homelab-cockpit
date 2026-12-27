# paperless-sidecar — Beleg-Aufhübschung + Kompression (P4, Ben-Spec 12.12.)
# Slim + Ghostscript + OpenCV-headless + PyMuPDF. Laufzeit OHNE Netz (network_mode: none).
FROM python:3.12-slim

RUN apt-get update \
 && apt-get install -y --no-install-recommends ghostscript \
 && rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir pymupdf opencv-python-headless numpy psycopg2-binary

COPY pipeline.py /app/pipeline.py

WORKDIR /data
CMD ["sleep", "infinity"]   # Keep-Alive: Pipeline laeuft per docker exec