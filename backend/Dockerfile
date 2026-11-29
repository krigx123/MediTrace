# Builds the React frontend, then runs the Flask API that also serves it.
FROM node:20-slim AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends tesseract-ocr fonts-liberation && rm -rf /var/lib/apt/lists/*
WORKDIR /srv/backend
COPY backend/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY database /srv/database
COPY backend/ ./
COPY --from=web /web/dist /srv/frontend/dist
EXPOSE 5000
CMD ["sh", "start.sh"]
