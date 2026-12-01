from pathlib import Path

import pytest

from comun.catalogo import (
    CATEGORIAS,
    Catalogo,
    Politica,
    Servicio,
    cargar_catalogo,
    cargar_politica,
    comprobar_politica,
)

CONFIG = Path(__file__).resolve().parent.parent / "config"


def test_el_catalogo_del_repositorio_es_valido():
    catalogo = cargar_catalogo(CONFIG / "dominios_ia.yaml")
    assert len(catalogo.servicios) > 0
    assert all(s.categoria in CATEGORIAS for s in catalogo.servicios)


def test_la_politica_del_repositorio_no_tiene_avisos():
    catalogo = cargar_catalogo(CONFIG / "dominios_ia.yaml")
    politica = cargar_politica(CONFIG / "politica.yaml")
    assert comprobar_politica(catalogo, politica) == []


def test_dominio_repetido_en_dos_servicios_da_error():
    with pytest.raises(ValueError, match="aparece en"):
        Catalogo(
            [
                Servicio("a", "A", "chat", ("ejemplo.com",)),
                Servicio("b", "B", "chat", ("EJEMPLO.com.",)),
            ]
        )


def test_categoria_desconocida_da_error():
    with pytest.raises(ValueError, match="Categoría desconocida"):
        Catalogo([Servicio("a", "A", "videojuegos", ("ejemplo.com",))])


def test_servicio_autorizado_mal_escrito_genera_aviso():
    catalogo = Catalogo([Servicio("copilot", "Copilot", "chat", ("copilot.microsoft.com",))])
    politica = Politica(servicios_autorizados={"copilto"}, categorias_riesgo={"api", "juegos"})
    avisos = comprobar_politica(catalogo, politica)
    assert any("copilto" in a for a in avisos)
    assert any("juegos" in a for a in avisos)


def test_modo_dlp_no_valido_da_error(tmp_path):
    fichero = tmp_path / "politica.yaml"
    fichero.write_text("dlp:\n  modo: borrar\n", encoding="utf-8")
    with pytest.raises(ValueError, match="Modo DLP no válido"):
        cargar_politica(fichero)
