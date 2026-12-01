from pathlib import Path

import pytest

from clasificador.clasificador import Clasificador, Consulta, interpretar_linea
from comun.catalogo import cargar_catalogo, cargar_politica
from comun.seudonimo import seudonimo

CONFIG = Path(__file__).resolve().parent.parent / "config"


@pytest.fixture
def clasificador():
    return Clasificador(
        cargar_catalogo(CONFIG / "dominios_ia.yaml"),
        cargar_politica(CONFIG / "politica.yaml"),
        clave_seudonimo="clave-de-prueba",
        ventana_segundos=30,
    )


@pytest.mark.parametrize(
    "linea, esperado",
    [
        (
            "Nov 30 19:12:01 dnsmasq[52]: query[A] chatgpt.com from 192.168.1.20",
            Consulta("A", "chatgpt.com", "192.168.1.20"),
        ),
        (
            "Nov 30 19:12:01: query[AAAA] API.OpenAI.com. from 10.0.0.7",
            Consulta("AAAA", "api.openai.com", "10.0.0.7"),
        ),
        ("Nov 30 19:12:01 dnsmasq[52]: forwarded chatgpt.com to 1.1.1.1", None),
        ("Nov 30 19:12:01 dnsmasq[52]: reply chatgpt.com is 104.18.32.47", None),
    ],
)
def test_interpretar_linea(linea, esperado):
    assert interpretar_linea(linea) == esperado


def test_dominio_que_no_es_de_ia_se_descarta(clasificador):
    assert clasificador.clasificar(Consulta("A", "www.elpais.com", "192.168.1.20"), ahora=0) is None


def test_subdominio_se_asigna_al_servicio_mas_especifico(clasificador):
    evento = clasificador.clasificar(Consulta("A", "api.openai.com", "192.168.1.20"), ahora=0)
    assert evento["servicio"] == "openai-api"
    assert evento["categoria"] == "api"


def test_dominio_parecido_no_se_confunde(clasificador):
    assert clasificador.clasificar(Consulta("A", "notchatgpt.com", "192.168.1.20"), ahora=0) is None


def test_servicio_no_autorizado_es_riesgo(clasificador):
    evento = clasificador.clasificar(Consulta("A", "chatgpt.com", "192.168.1.20"), ahora=0)
    assert evento["autorizado"] is False
    assert evento["riesgo"] is True


def test_servicio_autorizado_no_es_riesgo(clasificador):
    evento = clasificador.clasificar(Consulta("A", "copilot.microsoft.com", "192.168.1.20"), ahora=0)
    assert evento["autorizado"] is True
    assert evento["riesgo"] is False


def test_la_ip_no_aparece_en_el_evento(clasificador):
    evento = clasificador.clasificar(Consulta("A", "claude.ai", "192.168.1.20"), ahora=0)
    assert "192.168.1.20" not in str(evento)
    assert evento["equipo"] == seudonimo("192.168.1.20", "clave-de-prueba")


def test_repeticiones_dentro_de_la_ventana_se_agrupan(clasificador):
    c = Consulta("A", "claude.ai", "192.168.1.20")
    assert clasificador.clasificar(c, ahora=0) is not None
    assert clasificador.clasificar(c, ahora=10) is None
    assert clasificador.clasificar(c, ahora=31) is not None


def test_seudonimo_estable_y_dependiente_de_la_clave():
    assert seudonimo("10.0.0.1", "a") == seudonimo("10.0.0.1", "a")
    assert seudonimo("10.0.0.1", "a") != seudonimo("10.0.0.1", "b")
    with pytest.raises(ValueError):
        seudonimo("10.0.0.1", "")


def test_latido_actualiza_el_fichero_con_intervalo(tmp_path):
    from clasificador.clasificador import Latido

    fichero = tmp_path / "latido"
    latido = Latido(fichero, intervalo=3600)
    latido()
    assert fichero.exists()
    fichero.unlink()
    latido()  # dentro del intervalo no se vuelve a escribir
    assert not fichero.exists()


def test_latido_desactivado_no_hace_nada():
    from clasificador.clasificador import Latido

    Latido(None)()
