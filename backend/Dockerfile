FROM python:3.13-slim

WORKDIR /app

COPY backend/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

COPY backend/app ./app
COPY data ./data

ENV PYTHONPATH=/app
ENV DATASET_DIR=/app/data/twiggy_genie_v1
ENV MCP_SERVER_URL=http://127.0.0.1:8000/mcp

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
