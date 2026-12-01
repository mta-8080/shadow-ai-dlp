"""Complemento de mitmproxy: DLP para servicios de IA.

Solo se descifra el tráfico de los dominios del catálogo de IA; el resto pasa
por el proxy cifrado y sin inspeccionar (privacidad desde el diseño).

Para cada envío (POST, PUT, PATCH) a un servicio de IA:
  1. extrae el texto del cuerpo (prompt, formulario o documento adjunto);
  2. busca datos sensibles con los detectores (dlp/detectores.py);
  3. si encuentra algo, registra un evento en Splunk con el TIPO de dato y el
     número de apariciones, nunca con el dato en sí;
  4. en modo "bloqueo", corta el envío y devuelve una página explicativa.

Uso:  mitmdump -s dlp/dlp_addon.py
"""

from __future__ import annotations

import logging
import os
import re
import sys
import time
from pathlib import Path

from mitmproxy import ctx, http

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from detectores import detectar, extraer_texto  # noqa: E402

from comun.catalogo import cargar_catalogo, cargar_politica, comprobar_politica  # noqa: E402
from comun.envio import Emisor  # noqa: E402
from comun.seudonimo import seudonimo  # noqa: E402

log = logging.getLogger("dlp")

METODOS_ENVIO = {"POST", "PUT", "PATCH"}

PAGINA_BLOQUEO = """<!doctype html>
<html lang="es"><head><meta charset="utf-8"><title>Envío bloqueado</title>
<style>body{{font-family:system-ui,sans-serif;max-width:40rem;margin:4rem auto;line-height:1.5}}</style>
</head><body>
<h1>Envío bloqueado por la política de uso de IA</h1>
<p>El contenido que intentabas enviar a <strong>{servicio}</strong> contiene datos
que la empresa no permite compartir con servicios de IA externos
(<em>{tipos}</em>).</p>
<p>Si necesitas usar IA con este documento, utiliza la herramienta corporativa
autorizada o consulta con el equipo de seguridad.</p>
</body></html>"""


def _regex_dominio(dominio: str) -> str:
    """Regex para allow_hosts: el dominio y sus subdominios, con o sin puerto."""
    return r"(^|\.)" + re.escape(dominio) + r"(:\d+)?$"


class DLPInteligenciaArtificial:
    def __init__(self) -> None:
        config = Path(os.getenv("CONFIG_DIR", "/config"))
        self.catalogo = cargar_catalogo(config / "dominios_ia.yaml")
        self.politica = cargar_politica(config / "politica.yaml")
        for aviso in comprobar_politica(self.catalogo, self.politica):
            log.warning(aviso)
        self.clave = os.getenv("SEUDONIMO_CLAVE", "")
        if not self.clave or self.clave == "cambia-esta-clave":
            raise RuntimeError("Define SEUDONIMO_CLAVE en el fichero .env con un valor secreto propio.")
        self.emisor = Emisor(
            hec_url=os.getenv("HEC_URL", ""),
            hec_token=os.getenv("HEC_TOKEN", ""),
            indice=os.getenv("HEC_INDICE", "shadowai"),
            verificar_tls=os.getenv("HEC_VERIFICAR_TLS", "false").lower() == "true",
            fichero_jsonl=os.getenv("SALIDA_JSONL_DLP") or None,
            host=os.getenv("NOMBRE_SENSOR", "sensor-shadowai"),
        )

    def running(self) -> None:
        # Solo se intercepta (descifra) el tráfico de los dominios de IA
        ctx.options.update(allow_hosts=[_regex_dominio(d) for d in self.catalogo.dominios()])
        ctx.log.info(
            f"DLP activa en modo '{self.politica.modo_dlp}' para {len(self.catalogo.dominios())} dominios de IA"
        )

    def request(self, flow: http.HTTPFlow) -> None:
        if flow.request.method not in METODOS_ENVIO:
            return
        servicio = self.catalogo.buscar(flow.request.pretty_host)
        if servicio is None:
            return

        contenido = flow.request.get_content(strict=False) or b""
        if not contenido:
            return

        base = {
            "ts": time.time(),
            "equipo": seudonimo(flow.client_conn.peername[0], self.clave),
            "servicio": servicio.id,
            "servicio_nombre": servicio.nombre,
            "categoria": servicio.categoria,
            "autorizado": self.politica.autorizado(servicio),
            "dominio": flow.request.pretty_host,
            "metodo": flow.request.method,
            "bytes": len(contenido),
        }

        if len(contenido) > self.politica.max_bytes_inspeccion:
            self.emisor.enviar({**base, "accion": "no_inspeccionado"}, sourcetype="shadowai:dlp")
            return

        texto = extraer_texto(contenido, flow.request.headers.get("content-type", ""))
        detecciones = detectar(texto, self.politica.palabras_clave)
        if not detecciones:
            return

        bloquear = self.politica.modo_dlp == "bloqueo"
        self.emisor.enviar(
            {
                **base,
                "accion": "bloqueado" if bloquear else "detectado",
                "tipos": sorted(detecciones),
                "detecciones": detecciones,
                "total_detecciones": sum(detecciones.values()),
            },
            sourcetype="shadowai:dlp",
        )

        if bloquear:
            flow.response = http.Response.make(
                403,
                PAGINA_BLOQUEO.format(servicio=servicio.nombre, tipos=", ".join(sorted(detecciones))),
                {"Content-Type": "text/html; charset=utf-8"},
            )


addons = [DLPInteligenciaArtificial()]
