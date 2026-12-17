FROM python:3.12-slim
WORKDIR /app
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/app ./app
COPY data/SOURCES_REGISTRY.json /app/data/SOURCES_REGISTRY.json
COPY data/erhin_field_campaign_2013_2014.json /app/data/erhin_field_campaign_2013_2014.json
COPY data/erhin_published_annual_accumulation_2008_2013.json /app/data/erhin_published_annual_accumulation_2008_2013.json
COPY data/saih_telenivometer_stations.json /app/data/saih_telenivometer_stations.json
COPY data/che_erhin_weekly_2026_12_14.json /app/data/che_erhin_weekly_2026_12_14.json
COPY config/brand.yaml /app/config/brand.yaml
COPY database/init.sql /app/database/init.sql
COPY database/migrations /app/database/migrations
COPY backend/tests ./tests
COPY backend/pytest.ini .
COPY frontend ./frontend
ENV PYTHONPATH=/app FRONTEND_DIR=/app/frontend PUBLIC_SOURCE_REGISTRY=/app/data/SOURCES_REGISTRY.json ERHIN_FIELD_DATASET_PATH=/app/data/erhin_field_campaign_2013_2014.json ERHIN_PUBLISHED_DATASET_PATH=/app/data/erhin_published_annual_accumulation_2008_2013.json SAIH_SNOW_STATIONS_PATH=/app/data/saih_telenivometer_stations.json
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
