import io
import json
import zipfile

import pytest

from dlp.detectores import (
    detectar,
    dni_valido,
    extraer_texto,
    iban_valido,
    luhn_valido,
    normalizar,
)

PALABRAS = ["confidencial", "uso interno", "acuerdo de confidencialidad"]


# --- Validaciones ---------------------------------------------------------


def test_dni_valido():
    assert dni_valido("12345678", "Z")
    assert not dni_valido("12345678", "A")


def test_iban_valido():
    assert iban_valido("ES91 2100 0418 4502 0005 1332")
    assert not iban_valido("ES91 2100 0418 4502 0005 1333")


def test_luhn():
    assert luhn_valido("4111 1111 1111 1111")
    assert not luhn_valido("4111 1111 1111 1112")


# --- Detección ------------------------------------------------------------


@pytest.mark.parametrize(
    "texto, esperado",
    [
        ("El cliente con DNI 12345678Z firma el contrato", {"dni": 1}),
        ("DNI 12345678A (letra incorrecta)", {}),
        ("NIE X1234567L del trabajador", {"nie": 1}),
        ("Transferir a ES91 2100 0418 4502 0005 1332 antes del lunes", {"iban": 1}),
        ("Pago con la tarjeta 4111-1111-1111-1111", {"tarjeta": 1}),
        ("Mi teléfono es 612 345 678 y el código postal 28001", {}),
        ("DOCUMENTO CONFIDENCIAL - Uso Interno", {"palabra_clave": 2}),
        ("La información es confidencialísima", {}),
    ],
)
def test_detectar(texto, esperado):
    assert detectar(texto, PALABRAS) == esperado


def test_palabras_clave_ignoran_tildes_y_mayusculas():
    assert detectar("ACUERDO DE CONFIDENCIALIDAD", ["acuerdo de confidencialidad"]) == {"palabra_clave": 1}
    assert normalizar("Cláusula") == "clausula"


def test_iban_no_se_cuenta_tambien_como_tarjeta():
    resultado = detectar("IBAN: ES91 2100 0418 4502 0005 1332")
    assert resultado == {"iban": 1}


# --- Extracción de texto --------------------------------------------------


def test_extraer_texto_de_un_prompt_json():
    cuerpo = json.dumps(
        {"messages": [{"content": {"parts": ["Resume este contrato confidencial del DNI 12345678Z"]}}]}
    ).encode()
    texto = extraer_texto(cuerpo, "application/json")
    assert detectar(texto, PALABRAS) == {"dni": 1, "palabra_clave": 1}


def test_extraer_texto_con_caracteres_escapados_en_json():
    cuerpo = json.dumps({"prompt": "Información confidencial"}, ensure_ascii=True).encode()
    assert "Información confidencial" in extraer_texto(cuerpo, "application/json")


def _docx_minimo(texto: str) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as z:
        z.writestr("[Content_Types].xml", "<Types/>")
        z.writestr(
            "word/document.xml",
            f"<w:document><w:body><w:p><w:r><w:t>{texto}</w:t></w:r></w:p></w:body></w:document>",
        )
    return buffer.getvalue()


def test_extraer_texto_de_un_docx_dentro_de_un_formulario():
    docx = _docx_minimo("CONTRATO CONFIDENCIAL. Titular DNI 12345678Z")
    cuerpo = (
        b'--limite\r\nContent-Disposition: form-data; name="file"; filename="contrato.docx"\r\n\r\n'
        + docx
        + b"\r\n--limite--\r\n"
    )
    texto = extraer_texto(cuerpo, "multipart/form-data; boundary=limite")
    assert detectar(texto, PALABRAS) == {"dni": 1, "palabra_clave": 1}


def test_contrato_ficticio():
    from pathlib import Path

    from comun.catalogo import cargar_politica

    raiz = Path(__file__).resolve().parent.parent
    politica = cargar_politica(raiz / "config" / "politica.yaml")
    texto = (raiz / "datos-prueba" / "contrato_ficticio.txt").read_text(encoding="utf-8")
    resultado = detectar(texto, politica.palabras_clave)
    assert resultado["dni"] == 1
    assert resultado["nie"] == 1
    assert resultado["iban"] == 1
    assert resultado["palabra_clave"] >= 3
    assert "tarjeta" not in resultado


# --- Claves de API --------------------------------------------------------
# Las claves de las pruebas se montan por partes para que ningún escáner de
# secretos las confunda con claves reales.

CLAVE_OPENAI = "sk-" + "proj-" + "EjemploFalso" * 3
CLAVE_AWS = "AKIA" + "EJEMPLOFALSO1234"
TOKEN_GITHUB = "ghp_" + "EjemploFalso" * 3


def test_detecta_claves_de_api():
    texto = f"Configura OPENAI_API_KEY={CLAVE_OPENAI}, la clave {CLAVE_AWS} y el token {TOKEN_GITHUB}"
    assert detectar(texto) == {"clave_api": 3}


def test_detecta_clave_privada():
    texto = "-----BEGIN OPENSSH PRIVATE KEY-----\nb3BlbnNzaC1rZXktdjEAAAAA\n-----END OPENSSH PRIVATE KEY-----"
    assert detectar(texto) == {"clave_privada": 1}


def test_textos_parecidos_a_claves_no_cuentan():
    texto = "El modelo sk-learn y el desk-top no son claves. Tampoco AKIA123 ni ghp_corto."
    assert detectar(texto) == {}


def test_prompt_de_prueba_con_claves():
    from pathlib import Path

    texto = (Path(__file__).resolve().parent.parent / "datos-prueba" / "prompt_con_claves.txt").read_text(
        encoding="utf-8"
    )
    assert detectar(texto) == {"clave_api": 2}
