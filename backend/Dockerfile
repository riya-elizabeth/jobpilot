FROM python:3.11-slim

WORKDIR /app

# build-essential  — C extensions (chromadb, tokenizers)
# libpoppler-cpp-dev — pdfplumber PDF text extraction
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpoppler-cpp-dev \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy backend contents flat — bare imports resolve under PYTHONPATH=/app
COPY . .

# Bake the BGE model into the image so there's no internet dependency at runtime
RUN python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('BAAI/bge-small-en-v1.5')"

EXPOSE 8000

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
