FROM python:3.12-slim
WORKDIR /app
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/app ./app
COPY config/brand.yaml /app/config/brand.yaml
COPY database/init.sql /app/database/init.sql
COPY database/migrations /app/database/migrations
COPY backend/tests ./tests
COPY backend/pytest.ini .
COPY frontend ./frontend
ENV PYTHONPATH=/app FRONTEND_DIR=/app/frontend
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
