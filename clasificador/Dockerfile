# Se construye desde la raíz del repositorio (ver docker-compose.yml)
FROM python:3.12-slim

WORKDIR /app
COPY clasificador/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY comun/ comun/
COPY clasificador/clasificador.py clasificador/

# Se ejecuta como root para poder leer el log de Pi-hole, que se monta en
# solo lectura (ver docker-compose.yml).

CMD ["python", "-u", "clasificador/clasificador.py"]
