# Se construye desde la raíz del repositorio (ver docker-compose.yml)
FROM mitmproxy/mitmproxy:12.2.3

ENV PYTHONDONTWRITEBYTECODE=1

USER root
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY comun/ comun/
COPY dlp/detectores.py dlp/dlp_addon.py dlp/

# Puerto del proxy. Los equipos lo configuran como proxy HTTP y HTTPS e
# instalan el certificado de la CA desde http://mitm.it (ver docs/instalacion.md).
EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD python3 -c "import socket; socket.create_connection(('127.0.0.1', 8080), timeout=3)"

CMD ["mitmdump", "--listen-port", "8080", "-s", "/app/dlp/dlp_addon.py", "--set", "block_global=false"]
