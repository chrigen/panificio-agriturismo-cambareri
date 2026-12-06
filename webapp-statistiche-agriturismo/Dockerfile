FROM python:3.12-slim-bookworm
WORKDIR /srv
COPY webapp-statistiche-agriturismo/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY webapp-statistiche-agriturismo/app ./app
ENV PYTHONUNBUFFERED=1 PORT=8080
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT} --proxy-headers --forwarded-allow-ips='*'"]
