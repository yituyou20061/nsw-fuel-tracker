# 1. Start from an official, lightweight Python 3.13 Linux image
FROM python:3.13-slim

# 2. Show Python/uvicorn logs immediately in Cloud Run Logs
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# 3. Set working folder inside the container (like standing in nsw-fuel-tracker/)
WORKDIR /app

# 4. Install dependencies first (cached by Docker so rebuilds stay fast!)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 5. Copy your app code, web UI, and fallback sample CSV
COPY src ./src
COPY static ./static
COPY data/sample_fuel.csv ./data/sample_fuel.csv

# 6. Cloud Run sends web traffic to the $PORT env var (defaults to 8080)
EXPOSE 8080
CMD ["sh", "-c", "uvicorn src.main:app --host 0.0.0.0 --port ${PORT:-8080}"]