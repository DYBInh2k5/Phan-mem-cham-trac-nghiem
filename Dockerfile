FROM python:3.12-slim

WORKDIR /app

# System dependencies for OpenCV & PyMuPDF
RUN apt-get update && apt-get install -y --no-install-recommends \
    libglib2.0-0 \
    libgl1 \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt gunicorn

COPY . .

RUN mkdir -p /app/storage/uploads /app/storage/overlays /app/storage/exports

EXPOSE 5000

CMD ["sh", "-c", "gunicorn --preload --bind 0.0.0.0:${PORT:-5000} --workers 2 --timeout 120 run:app"]

