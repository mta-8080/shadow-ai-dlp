#!/usr/bin/env bash
# Simula consultas DNS de un equipo de la oficina contra el sensor.
# Sirve para probar el clasificador sin abrir los servicios en el navegador.
#
#   ./scripts/simular_uso.sh              # sensor en este equipo
#   ./scripts/simular_uso.sh 192.168.1.50 # sensor en la Raspberry Pi
#
# Resultado esperado: en datos/salida/dns.jsonl aparecen SOLO los dominios de IA.

set -euo pipefail
SENSOR="${1:-127.0.0.1}"

DOMINIOS=(
  # Servicios de IA (deben aparecer)
  chatgpt.com
  claude.ai
  gemini.google.com
  copilot.microsoft.com     # autorizado en config/politica.yaml
  api.openai.com            # categoría api
  huggingface.co            # categoría modelos
  chat.deepseek.com
  # Otros dominios (NO deben aparecer)
  www.elpais.com
  www.google.com
  github.com
)

if command -v dig >/dev/null 2>&1; then
  consultar() { dig +short "@$SENSOR" "$1" >/dev/null || true; }
elif command -v nslookup >/dev/null 2>&1; then
  consultar() { nslookup "$1" "$SENSOR" >/dev/null 2>&1 || true; }
else
  echo "Necesitas dig o nslookup" >&2
  exit 1
fi

for dominio in "${DOMINIOS[@]}"; do
  echo "Consultando $dominio"
  consultar "$dominio"
done
echo "Hecho. Revisa: docker compose logs clasificador"
