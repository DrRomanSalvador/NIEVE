FROM python:3.12-slim
# Rasterio/GDAL wheels need the system Expat shared library at runtime.
RUN apt-get update \
    && apt-get install -y --no-install-recommends libexpat1 \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
# Fail the image build if the native raster runtime dependency is absent.
RUN python -c "import ctypes; ctypes.CDLL('libexpat.so.1'); import rasterio; exec('with rasterio.Env(): pass')"
COPY backend/app ./app
COPY docs/agent/SCIENTIFIC_EXECUTION_PLAN.json /app/docs/agent/SCIENTIFIC_EXECUTION_PLAN.json
COPY docs/validation/independent_backtest/artifacts/independent_backtest_report.json /app/docs/validation/independent_backtest/artifacts/independent_backtest_report.json
COPY data/SOURCES_REGISTRY.json /app/data/SOURCES_REGISTRY.json
COPY data/erhin_field_campaign_2013_2014.json /app/data/erhin_field_campaign_2013_2014.json
COPY data/erhin_published_annual_accumulation_2008_2013.json /app/data/erhin_published_annual_accumulation_2008_2013.json
COPY data/saih_telenivometer_stations.json /app/data/saih_telenivometer_stations.json
COPY data/che_erhin_weekly_2026_12_14.json /app/data/che_erhin_weekly_2026_12_14.json
COPY data/erhin_historical_acquisition_manifest.json /app/data/erhin_historical_acquisition_manifest.json
COPY data/erhin_historical_coverage.json /app/data/erhin_historical_coverage.json
COPY config/brand.yaml /app/config/brand.yaml
COPY database/init.sql /app/database/init.sql
COPY database/migrations /app/database/migrations
COPY backend/tests ./tests
COPY backend/pytest.ini .
COPY frontend ./frontend
ENV ERHIN_HISTORICAL_DATA_DIR=/app/data PYTHONPATH=/app FRONTEND_DIR=/app/frontend PUBLIC_SOURCE_REGISTRY=/app/data/SOURCES_REGISTRY.json ERHIN_FIELD_DATASET_PATH=/app/data/erhin_field_campaign_2013_2014.json ERHIN_PUBLISHED_DATASET_PATH=/app/data/erhin_published_annual_accumulation_2008_2013.json SAIH_SNOW_STATIONS_PATH=/app/data/saih_telenivometer_stations.json
RUN python -c "from app.erhin_historical_api import historical_coverage; r=historical_coverage(limit=1); assert r.get('status') == 'OK' and r.get('pagination', {}).get('total', 0) > 0 and r.get('raw_archive', {}).get('status') == 'MANIFEST_ONLY'"
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
