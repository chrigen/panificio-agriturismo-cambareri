FROM python:3.12-slim-bookworm

# Firebird 3 (archivi ODS 12) dai pacchetti Debian, in modalità embedded: nessun server.
RUN apt-get update \
 && apt-get install -y --no-install-recommends libfbclient2 firebird3.0-server-core firebird3.0-common libncurses5 curl ca-certificates \
 && rm -rf /var/lib/apt/lists/*

# Firebird 2.5 (archivi ODS 11) dal pacchetto ufficiale, solo le librerie embedded.
RUN curl -fsSL -o /tmp/fb25.tgz https://github.com/FirebirdSQL/firebird/releases/download/R2_5_9/FirebirdCS-2.5.9.27139-0.amd64.tar.gz \
 && mkdir -p /tmp/fb25 && tar xzf /tmp/fb25.tgz -C /tmp/fb25 \
 && tar xzf /tmp/fb25/*/buildroot.tar.gz -C /tmp/fb25 ./opt/firebird \
 && mv /tmp/fb25/opt/firebird /opt/firebird25 \
 && mkdir -p /opt/firebird25/compat \
 && rm -rf /tmp/fb25 /tmp/fb25.tgz

WORKDIR /app
COPY easyfatt-sync-agriturismo/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY easyfatt-sync-agriturismo/sync ./sync

ENV PYTHONUNBUFFERED=1 WORK_DIR=/tmp/easyfatt
CMD ["python", "-m", "sync.main"]
