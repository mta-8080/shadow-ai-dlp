"""Clasificador DNS de Shadow AI.

Lee en tiempo real el log de consultas de Pi-hole, se queda solo con las
consultas a servicios de IA del catálogo, las etiqueta según la política de la
empresa y las envía a Splunk. El resto de consultas se descarta sin guardarse.

Configuración por variables de entorno (ver .env.example).
"""

from __future__ import annotations

import logging
import os
import re
import sys
import time
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from comun.catalogo import Catalogo, Politica, cargar_catalogo, cargar_politica, comprobar_politica  # noqa: E402
from comun.envio import Emisor  # noqa: E402
from comun.seudonimo import seudonimo  # noqa: E402

log = logging.getLogger("clasificador")

# Ejemplo de línea:  Nov 30 19:12:01 dnsmasq[52]: query[A] chatgpt.com from 192.168.1.20
PATRON_CONSULTA = re.compile(r"query\[(?P<tipo>[A-Za-z0-9]+)\]\s+(?P<dominio>\S+)\s+from\s+(?P<cliente>\S+)")


@dataclass(frozen=True)
class Consulta:
    tipo: str
    dominio: str
    cliente: str


def interpretar_linea(linea: str) -> Consulta | None:
    """Extrae la consulta DNS de una línea del log, o None si no es una consulta."""
    m = PATRON_CONSULTA.search(linea)
    if not m:
        return None
    return Consulta(
        tipo=m.group("tipo").upper(),
        dominio=m.group("dominio").lower().rstrip("."),
        cliente=m.group("cliente"),
    )


class Clasificador:
    def __init__(
        self,
        catalogo: Catalogo,
        politica: Politica,
        clave_seudonimo: str,
        ventana_segundos: float = 30.0,
    ):
        self.catalogo = catalogo
        self.politica = politica
        self.clave = clave_seudonimo
        self.ventana = ventana_segundos
        self._vistos: dict[tuple[str, str], float] = {}

    def clasificar(self, consulta: Consulta, ahora: float | None = None) -> dict | None:
        """Devuelve el evento para Splunk, o None si la consulta se descarta.

        Se descarta si no es de un servicio de IA (privacidad desde el diseño)
        o si es una repetición del mismo equipo y dominio dentro de la ventana
        (los navegadores repiten mucho las consultas).
        """
        servicio = self.catalogo.buscar(consulta.dominio)
        if servicio is None:
            return None

        ahora = time.time() if ahora is None else ahora
        equipo = seudonimo(consulta.cliente, self.clave)
        clave_ventana = (equipo, consulta.dominio)
        ultimo = self._vistos.get(clave_ventana)
        if ultimo is not None and ahora - ultimo < self.ventana:
            return None
        self._vistos[clave_ventana] = ahora
        self._limpiar(ahora)

        autorizado = self.politica.autorizado(servicio)
        riesgo = (not autorizado) or servicio.categoria in self.politica.categorias_riesgo
        return {
            "ts": ahora,
            "equipo": equipo,
            "dominio": consulta.dominio,
            "tipo_consulta": consulta.tipo,
            "servicio": servicio.id,
            "servicio_nombre": servicio.nombre,
            "categoria": servicio.categoria,
            "autorizado": autorizado,
            "riesgo": riesgo,
        }

    def _limpiar(self, ahora: float) -> None:
        if len(self._vistos) > 10_000:
            self._vistos = {k: t for k, t in self._vistos.items() if ahora - t < self.ventana}


class Latido:
    """Actualiza un fichero cada cierto tiempo para indicar que el proceso sigue vivo.

    El healthcheck de Docker comprueba la fecha de modificación del fichero.
    """

    def __init__(self, ruta: Path | None, intervalo: float = 15.0):
        self.ruta = ruta
        self.intervalo = intervalo
        self._ultimo = 0.0

    def __call__(self) -> None:
        if self.ruta is None:
            return
        ahora = time.time()
        if ahora - self._ultimo >= self.intervalo:
            self.ruta.touch()
            self._ultimo = ahora


def seguir_fichero(ruta: Path, desde_inicio: bool = False, pausa: float = 0.5, al_esperar=None):
    """Generador que devuelve las líneas nuevas de un fichero, como `tail -F`.

    Aguanta la rotación diaria de Pi-hole: si el fichero se sustituye o se
    trunca, lo vuelve a abrir desde el principio. Si se pasa `al_esperar`, se
    llama cada vez que no hay líneas nuevas (se usa para el latido).
    """
    while not ruta.exists():
        log.info("Esperando a que exista %s ...", ruta)
        if al_esperar:
            al_esperar()
        time.sleep(2)

    f = ruta.open("r", encoding="utf-8", errors="replace")
    inodo = os.fstat(f.fileno()).st_ino
    if not desde_inicio:
        f.seek(0, os.SEEK_END)

    while True:
        linea = f.readline()
        if linea:
            yield linea
            continue
        if al_esperar:
            al_esperar()
        time.sleep(pausa)
        try:
            estado = ruta.stat()
        except FileNotFoundError:
            continue
        if estado.st_ino != inodo or estado.st_size < f.tell():
            log.info("Log rotado o truncado; se vuelve a abrir %s", ruta)
            f.close()
            f = ruta.open("r", encoding="utf-8", errors="replace")
            inodo = os.fstat(f.fileno()).st_ino


def main() -> None:
    logging.basicConfig(level=os.getenv("NIVEL_LOG", "INFO"), format="%(asctime)s %(levelname)s %(message)s")

    clave = os.getenv("SEUDONIMO_CLAVE", "")
    if not clave or clave == "cambia-esta-clave":
        log.error("Define SEUDONIMO_CLAVE en el fichero .env con un valor secreto propio.")
        sys.exit(1)

    config = Path(os.getenv("CONFIG_DIR", "/config"))
    catalogo = cargar_catalogo(config / "dominios_ia.yaml")
    politica = cargar_politica(config / "politica.yaml")
    for aviso in comprobar_politica(catalogo, politica):
        log.warning(aviso)
    clasificador = Clasificador(
        catalogo,
        politica,
        clave,
        ventana_segundos=float(os.getenv("VENTANA_SEGUNDOS", "30")),
    )
    emisor = Emisor(
        hec_url=os.getenv("HEC_URL", ""),
        hec_token=os.getenv("HEC_TOKEN", ""),
        indice=os.getenv("HEC_INDICE", "shadowai"),
        verificar_tls=os.getenv("HEC_VERIFICAR_TLS", "false").lower() == "true",
        fichero_jsonl=os.getenv("SALIDA_JSONL") or None,
        host=os.getenv("NOMBRE_SENSOR", "sensor-shadowai"),
    )

    ruta_log = Path(os.getenv("PIHOLE_LOG", "/var/log/pihole/pihole.log"))
    log.info(
        "Clasificador iniciado: %d servicios de IA, destino %s",
        len(catalogo.servicios),
        emisor.hec_url or "salida estándar",
    )
    ruta_latido = os.getenv("FICHERO_LATIDO")
    latido = Latido(Path(ruta_latido) if ruta_latido else None)
    for linea in seguir_fichero(
        ruta_log,
        desde_inicio=os.getenv("LEER_DESDE_INICIO") == "true",
        al_esperar=latido,
    ):
        latido()
        consulta = interpretar_linea(linea)
        if consulta is None:
            continue
        evento = clasificador.clasificar(consulta)
        if evento:
            emisor.enviar(evento, sourcetype="shadowai:dns")


if __name__ == "__main__":
    main()
