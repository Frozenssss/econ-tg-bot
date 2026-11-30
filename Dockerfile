FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PORT=7860 \
    DB_PATH=/data/game.db

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY bot.py db.py data.py ./

RUN mkdir -p /data

CMD ["python", "bot.py"]
