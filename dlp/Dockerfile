# Se construye desde la raíz del repositorio (ver docker-compose.yml)
FROM mitmproxy/mitmproxy:latest

USER root
RUN pip install --no-cache-dir PyYAML requests
WORKDIR /app
COPY comun/ comun/
COPY dlp/detectores.py dlp/dlp_addon.py dlp/

# El puerto 8080 es el proxy. Los equipos lo configuran como proxy HTTP/HTTPS
# e instalan el certificado de la CA desde http://mitm.it (ver docs/instalacion.md).
EXPOSE 8080
CMD ["mitmdump", "--listen-port", "8080", "-s", "/app/dlp/dlp_addon.py", "--set", "block_global=false"]
