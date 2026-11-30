"""Carga del catálogo de servicios de IA y de la política de la empresa."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import yaml


@dataclass(frozen=True)
class Servicio:
    id: str
    nombre: str
    categoria: str
    dominios: tuple[str, ...]


@dataclass
class Politica:
    servicios_autorizados: set[str] = field(default_factory=set)
    categorias_riesgo: set[str] = field(default_factory=set)
    modo_dlp: str = "monitor"
    palabras_clave: list[str] = field(default_factory=list)
    max_bytes_inspeccion: int = 5_000_000

    def autorizado(self, servicio: Servicio) -> bool:
        return servicio.id in self.servicios_autorizados


class Catalogo:
    """Busca a qué servicio de IA pertenece un dominio.

    Un dominio del catálogo cubre también sus subdominios: "openai.com"
    reconoce "api.openai.com", pero no "notopenai.com".
    """

    def __init__(self, servicios: list[Servicio]):
        self.servicios = servicios
        self._indice: dict[str, Servicio] = {}
        for servicio in servicios:
            for dominio in servicio.dominios:
                self._indice[dominio.lower().strip(".")] = servicio

    def buscar(self, dominio: str) -> Servicio | None:
        """Devuelve el servicio del dominio, o None si no es de IA.

        Si un dominio encaja con varias entradas gana la más específica
        (por ejemplo, "api.openai.com" frente a "openai.com").
        """
        partes = dominio.lower().strip(".").split(".")
        for i in range(len(partes) - 1):
            candidato = ".".join(partes[i:])
            if candidato in self._indice:
                return self._indice[candidato]
        return None

    def dominios(self) -> list[str]:
        return sorted(self._indice)


def cargar_catalogo(ruta: str | Path) -> Catalogo:
    datos = yaml.safe_load(Path(ruta).read_text(encoding="utf-8"))
    servicios = [
        Servicio(
            id=s["id"],
            nombre=s.get("nombre", s["id"]),
            categoria=s.get("categoria", "chat"),
            dominios=tuple(s.get("dominios", [])),
        )
        for s in datos.get("servicios", [])
    ]
    return Catalogo(servicios)


def cargar_politica(ruta: str | Path) -> Politica:
    datos = yaml.safe_load(Path(ruta).read_text(encoding="utf-8")) or {}
    dlp = datos.get("dlp", {}) or {}
    modo = str(dlp.get("modo", "monitor")).lower()
    if modo not in ("monitor", "bloqueo"):
        raise ValueError(f"Modo DLP no válido: {modo!r} (usa 'monitor' o 'bloqueo')")
    return Politica(
        servicios_autorizados=set(datos.get("servicios_autorizados", []) or []),
        categorias_riesgo=set(datos.get("categorias_riesgo", []) or []),
        modo_dlp=modo,
        palabras_clave=list(dlp.get("palabras_clave", []) or []),
        max_bytes_inspeccion=int(dlp.get("max_bytes_inspeccion", 5_000_000)),
    )
