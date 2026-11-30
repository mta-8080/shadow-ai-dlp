"""Seudonimización de equipos.

En los eventos nunca se guarda la IP real del equipo, sino un identificador
derivado con HMAC-SHA256 y una clave secreta (SEUDONIMO_CLAVE). Con la misma
clave, la misma IP produce siempre el mismo seudónimo, así que se pueden
agrupar eventos de un equipo sin saber cuál es.

Volver a identificar el equipo solo es posible con la clave y la lista de IPs
de la red, y debe hacerse siguiendo el procedimiento de docs/privacidad.md.
"""

from __future__ import annotations

import hashlib
import hmac


def seudonimo(valor: str, clave: str, longitud: int = 12) -> str:
    if not clave:
        raise ValueError("Falta la clave de seudonimización (SEUDONIMO_CLAVE)")
    resumen = hmac.new(clave.encode(), valor.encode(), hashlib.sha256).hexdigest()
    return "eq-" + resumen[:longitud]
