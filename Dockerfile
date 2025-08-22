FROM python:3.11-slim

WORKDIR /app

# system dependencies
RUN apt-get update && apt-get install -y \
    ffmpeg \
    git \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Render will set PORT; default to 10000 if not provided
ENV PORT=10000
CMD ["bash", "-lc", "uvicorn server:app --host 0.0.0.0 --port ${PORT}"]
