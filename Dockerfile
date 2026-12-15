FROM python:3.13-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY bot ./bot
COPY content ./content
ENV PYTHONUNBUFFERED=1 DB_PATH=/data/sonno.db
VOLUME ["/data"]
CMD ["python", "-m", "bot.main"]
