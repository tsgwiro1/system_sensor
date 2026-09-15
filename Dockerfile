FROM python:3.11-slim-bookworm

# System-Abhängigkeiten installieren
# wireless-tools bringt 'iwgetid' mit, i2c-tools 'i2cdetect'
RUN apt-get update && apt-get install -y --no-install-recommends \
    i2c-tools \
    wireless-tools \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Anforderungen kopieren und installieren
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Den Code kopieren
COPY src/ .

ENTRYPOINT ["python3", "system_sensors.py", "settings.yaml"]
