FROM python:3.13-slim
WORKDIR /app
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/ backend/
COPY config/watchlist.json config/tsetmc_instruments.json config/
ENV DJANGO_SETTINGS_MODULE=backend.settings
CMD ["gunicorn", "backend.wsgi:application", "--bind", "0.0.0.0:8000", "--threads", "4", "--preload"]
