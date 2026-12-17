FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app/bot

COPY bot/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

COPY bot/main.py bot/config.py bot/api_client.py bot/questions_bank.py ./
COPY bot/handlers ./handlers

CMD ["python", "main.py"]
