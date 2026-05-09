FROM python:3.11-slim-bookworm

# System-Abhängigkeiten installieren
# wireless-tools bringt 'iwgetid' mit
RUN apt-get update && apt-get install -y \
    python3-apt \
    i2c-tools \
    wireless-tools \
    gcc \
    python3-dev \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Anforderungen kopieren und installieren
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Den Code kopieren
COPY src/ .

# WICHTIG: Damit das 'apt' Paket vom System im Python-Pfad landet
ENV PYTHONPATH="/usr/lib/python3/dist-packages:${PYTHONPATH}"

ENTRYPOINT ["python3", "system_sensors.py", "settings.yaml"]