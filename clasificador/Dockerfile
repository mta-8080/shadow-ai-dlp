# Se construye desde la raíz del repositorio (ver docker-compose.yml)
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    FICHERO_LATIDO=/tmp/latido

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY comun/ comun/
COPY clasificador/clasificador.py clasificador/

# Se ejecuta como root para poder leer el log de Pi-hole, que se monta en
# solo lectura (ver docker-compose.yml).

# El clasificador actualiza /tmp/latido mientras funciona
HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
    CMD python -c "import os, sys, time; sys.exit(0 if time.time() - os.path.getmtime(os.environ['FICHERO_LATIDO']) < 60 else 1)"

CMD ["python", "clasificador/clasificador.py"]
