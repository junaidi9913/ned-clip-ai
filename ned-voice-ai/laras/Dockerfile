FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN apt-get update \
 && apt-get install -y --no-install-recommends ffmpeg ca-certificates \
 && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY webapp.py validation.py audio_validation.py index.html ./
EXPOSE 8088
CMD ["uvicorn", "webapp:app", "--host", "0.0.0.0", "--port", "8088", "--workers", "1"]
