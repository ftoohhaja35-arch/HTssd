# Backend image for a future host (Render, Koyeb, Fly). Not built or pushed by this repo.
# Build from hcore/backend: docker build -f ../deploy/Dockerfile .
FROM python:3.12-slim

WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV APP_ENV=production

COPY requirements.txt requirements-prod.txt ./
RUN pip install --no-cache-dir -r requirements-prod.txt

COPY . .
RUN mkdir -p /app/media /app/staticfiles

EXPOSE 8000
# PORT is injected by the host. The script migrates schema hcore, then binds 0.0.0.0.
CMD ["sh", "scripts/start_api.sh"]
