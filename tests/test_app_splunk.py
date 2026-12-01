"""Comprobaciones de coherencia de la app de Splunk (sin necesidad de Splunk)."""

import re
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

APP = Path(__file__).resolve().parent.parent / "splunk" / "shadowai"


def leer_conf(ruta: Path) -> dict[str, dict[str, str]]:
    """Lector mínimo de ficheros .conf de Splunk, con líneas continuadas por '\\'."""
    estrofas: dict[str, dict[str, str]] = {}
    actual = None
    clave = None
    continuar = False
    for linea in ruta.read_text(encoding="utf-8").splitlines():
        if continuar and actual is not None and clave is not None:
            actual[clave] += "\n" + linea.rstrip("\\").rstrip()
            continuar = linea.endswith("\\")
            continue
        if not linea.strip() or linea.lstrip().startswith("#"):
            continue
        if linea.startswith("["):
            actual = estrofas.setdefault(linea.strip()[1:-1], {})
            continue
        clave, _, valor = linea.partition("=")
        clave = clave.strip()
        actual[clave] = valor.strip().rstrip("\\").rstrip()
        continuar = linea.endswith("\\")
    return estrofas


MACROS = leer_conf(APP / "default" / "macros.conf")
BUSQUEDAS = leer_conf(APP / "default" / "savedsearches.conf")


def macros_usadas(texto: str) -> set[str]:
    return set(re.findall(r"`([a-z0-9_]+)`", texto))


def test_hay_nueve_detecciones_numeradas():
    assert len(BUSQUEDAS) == 9
    assert all(re.match(r"SAI-\d{3} ", nombre) for nombre in BUSQUEDAS)


@pytest.mark.parametrize("nombre", sorted(BUSQUEDAS))
def test_cada_deteccion_usa_macros_que_existen(nombre):
    busqueda = BUSQUEDAS[nombre]["search"]
    for macro in macros_usadas(busqueda):
        assert macro in MACROS, f"{nombre} usa la macro {macro}, que no está en macros.conf"


@pytest.mark.parametrize("nombre", sorted(BUSQUEDAS))
def test_cada_deteccion_termina_con_su_filtro(nombre):
    numero = nombre[4:7]
    ultima_linea = BUSQUEDAS[nombre]["search"].strip().splitlines()[-1]
    assert re.search(rf"`sai_{numero}_[a-z_]+_filter`$", ultima_linea.strip())


@pytest.mark.parametrize("nombre", sorted(BUSQUEDAS))
def test_las_alertas_tienen_programacion(nombre):
    estrofa = BUSQUEDAS[nombre]
    if estrofa.get("enableSched") == "1":
        assert "cron_schedule" in estrofa
        assert "alert.severity" in estrofa


def test_el_panel_es_xml_valido_y_sus_busquedas_existen():
    for vista in (APP / "default" / "data" / "ui").rglob("*.xml"):
        ET.parse(vista)
    panel = (APP / "default" / "data" / "ui" / "views" / "shadowai_panel.xml").read_text(encoding="utf-8")
    for macro in macros_usadas(panel):
        assert macro in MACROS
    for referenciada in re.findall(r'savedsearch "([^"]+)"', panel):
        assert referenciada in BUSQUEDAS


def test_retencion_de_30_dias():
    indices = leer_conf(APP / "default" / "indexes.conf")
    assert indices["shadowai"]["frozenTimePeriodInSecs"] == str(30 * 24 * 3600)
