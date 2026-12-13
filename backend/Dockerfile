FROM node:22-alpine AS map-vendor
WORKDIR /vendor-build
RUN npm init -y \
    && npm install --no-audit --no-fund --save-exact maplibre-gl@5.24.1 pmtiles@4.5.0 \
    && mkdir -p /vendor/maplibre /vendor/pmtiles \
    && cp node_modules/maplibre-gl/dist/maplibre-gl.js /vendor/maplibre/ \
    && cp node_modules/maplibre-gl/dist/maplibre-gl.css /vendor/maplibre/ \
    && cp node_modules/pmtiles/dist/pmtiles.js /vendor/pmtiles/ \
    && cp package-lock.json /vendor/npm-package-lock.json

FROM python:3.12-slim
WORKDIR /app
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/app ./app
COPY database/init.sql /app/database/init.sql
COPY database/migrations /app/database/migrations
COPY backend/tests ./tests
COPY backend/pytest.ini .
COPY frontend ./frontend
COPY --from=map-vendor /vendor /app/frontend/vendor
ENV PYTHONPATH=/app FRONTEND_DIR=/app/frontend
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
