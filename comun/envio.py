"""Envío de eventos a Splunk (HTTP Event Collector) o a un fichero JSONL.

Si HEC_URL está vacío, los eventos se escriben en un fichero JSON Lines y en la
salida estándar. Así se puede desarrollar y probar sin tener Splunk instalado.
"""

from __future__ import annotations

import json
import logging
import time
from pathlib import Path

import requests

log = logging.getLogger(__name__)


class Emisor:
    def __init__(
        self,
        hec_url: str = "",
        hec_token: str = "",
        indice: str = "shadowai",
        verificar_tls: bool = False,
        fichero_jsonl: str | Path | None = None,
        host: str = "sensor-shadowai",
        timeout: float = 5.0,
    ):
        self.hec_url = hec_url.rstrip("/")
        self.hec_token = hec_token
        self.indice = indice
        self.verificar_tls = verificar_tls
        self.host = host
        self.timeout = timeout
        self.fichero = Path(fichero_jsonl) if fichero_jsonl else None
        if self.fichero:
            self.fichero.parent.mkdir(parents=True, exist_ok=True)
        self._sesion = requests.Session()
        if not verificar_tls:
            requests.packages.urllib3.disable_warnings()  # certificado autofirmado de Splunk

    def enviar(self, evento: dict, sourcetype: str) -> bool:
        """Envía un evento. Devuelve True si se ha entregado a algún destino."""
        entregado = False
        if self.fichero:
            with self.fichero.open("a", encoding="utf-8") as f:
                f.write(json.dumps({"sourcetype": sourcetype, **evento}, ensure_ascii=False) + "\n")
            entregado = True

        if not self.hec_url:
            print(json.dumps({"sourcetype": sourcetype, **evento}, ensure_ascii=False), flush=True)
            return True

        carga = {
            "time": evento.get("ts", time.time()),
            "host": self.host,
            "index": self.indice,
            "sourcetype": sourcetype,
            "event": evento,
        }
        try:
            r = self._sesion.post(
                f"{self.hec_url}/services/collector/event",
                headers={"Authorization": f"Splunk {self.hec_token}"},
                json=carga,
                verify=self.verificar_tls,
                timeout=self.timeout,
            )
            if r.status_code != 200:
                log.warning("Splunk HEC respondió %s: %s", r.status_code, r.text[:200])
                return entregado
            return True
        except requests.RequestException as exc:
            log.warning("No se pudo enviar a Splunk HEC: %s", exc)
            return entregado
