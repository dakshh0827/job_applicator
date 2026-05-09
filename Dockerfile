# ─────────────────────────────────────────────
#  AI Job Application Agent — Docker Image
# ─────────────────────────────────────────────
FROM python:3.11-slim

# Install system dependencies for Playwright (Chromium)
RUN apt-get update && apt-get install -y \
    wget curl gnupg \
    libnss3 libatk1.0-0 libatk-bridge2.0-0 \
    libcups2 libdrm2 libxkbcommon0 libxcomposite1 \
    libxdamage1 libxfixes3 libxrandr2 libgbm1 \
    libasound2 libpango-1.0-0 libpangocairo-1.0-0 \
    libgtk-3-0 libx11-xcb1 libxcb-dri3-0 \
    fonts-liberation libappindicator3-1 \
    xdg-utils xvfb \
    && rm -rf /var/lib/apt/lists/*

# Set working directory
WORKDIR /app

# Copy requirements first (layer caching)
COPY requirements.txt .

# Install Python dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Install Playwright browsers
RUN playwright install chromium
RUN playwright install-deps chromium

# Copy source code
COPY src/ ./src/
COPY cli.py .
COPY .env.example .env.example

# Create directories
RUN mkdir -p logs uploads output

# Set environment defaults
ENV PYTHONUNBUFFERED=1
ENV HEADLESS=false
ENV LOG_LEVEL=INFO
ENV MAX_JOBS_PER_PLATFORM=10
ENV APPLICATION_DELAY_SECONDS=3

# Expose API port
EXPOSE 8000

# Default: run the web API server
CMD ["python", "src/main.py"]