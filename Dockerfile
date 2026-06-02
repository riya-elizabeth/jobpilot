FROM python:3.11-slim

WORKDIR /app

# Install system deps for pdfplumber + reportlab
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpoppler-cpp-dev \
    supervisor \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Pre-download BGE model so it's baked into the image (no internet needed at runtime)
RUN python3 -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('BAAI/bge-small-en-v1.5')"

EXPOSE 8080

CMD ["supervisord", "-c", "supervisord.conf"]
