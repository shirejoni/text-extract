# Use an official lightweight Python image
FROM python:3.10-slim

# Install system dependencies for textract
RUN apt-get update && apt-get install -y \
    poppler-utils \
    tesseract-ocr \
    libxml2-dev \
    libxslt1-dev \
    antiword \
    unrtf \
    python3-dev \
    catdoc \
    xpdf \
    ffmpeg \
    && rm -rf /var/lib/apt/lists/*

# Set working directory
WORKDIR /app

# Copy project files
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app.py .

# Expose API port
EXPOSE 8000

# Run FastAPI with uvicorn
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000"]
