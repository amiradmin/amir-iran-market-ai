FROM python:3.13-slim
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 && rm -rf /var/lib/apt/lists/*
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/ backend/
COPY config/watchlist.json config/tsetmc_instruments.json config/
ENV PYTHONDONTWRITEBYTECODE=1
ENV DJANGO_SETTINGS_MODULE=backend.settings
CMD ["sh", "-c", "python -m django migrate --noinput && exec gunicorn backend.wsgi:application --bind 0.0.0.0:8000 --threads 4 --preload"]
