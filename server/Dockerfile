FROM python:3.11-slim

WORKDIR /app

# System dependencies for Manim
RUN apt-get update && apt-get install -y \
    cairo-utils libcairo2-dev libpango1.0-dev ffmpeg \
    sox fonts-noto-cjk \
    && rm -rf /var/lib/apt/lists/*

COPY pyproject.toml .
RUN pip install --no-cache-dir -e ".[dev]"

COPY app/ ./app/

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--reload"]
