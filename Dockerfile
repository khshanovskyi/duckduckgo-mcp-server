FROM python:3.11-slim

WORKDIR /app

RUN apt-get update && apt-get install -y \
    gcc \
    && rm -rf /var/lib/apt/lists/*

COPY src/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY src/server.py .

ENV MCP_TRANSPORT=stdio

EXPOSE 8000

CMD ["python", "server.py"]