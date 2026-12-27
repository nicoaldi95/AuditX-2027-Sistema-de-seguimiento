FROM node:24-bookworm-slim AS ui
WORKDIR /ui
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim
WORKDIR /srv
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd --create-home tracker
COPY app.py domain.py reports.py seed.json ./
COPY migrations migrations
COPY --from=ui /ui/dist frontend/dist
RUN mkdir instance && chown tracker instance
USER tracker
ENV PRODUCTION=1
CMD ["sh","-c","exec gunicorn -w 2 --threads 3 -b 0.0.0.0:${PORT:-8000} app:app"]
