"""Detectores de datos sensibles para la DLP.

No dependen de mitmproxy, así que se pueden probar con pytest en cualquier
equipo. Los detectores de documentos de identidad y datos bancarios validan lo
que encuentran (letra del DNI, dígitos de control del IBAN, algoritmo de Luhn
de las tarjetas) para reducir falsos positivos. Las claves de API se reconocen
por el prefijo que usa cada proveedor.

Los detectores solo cuentan coincidencias: nunca devuelven ni guardan el dato
encontrado.
"""

from __future__ import annotations

import io
import json
import re
import unicodedata
import zipfile

LETRAS_DNI = "TRWAGMYFPDXBNJZSQVHLCKE"

RE_DNI = re.compile(r"(?<![\dA-Za-z])(\d{8})[-\s]?([A-Za-z])(?![\dA-Za-z])")
RE_NIE = re.compile(r"(?<![\dA-Za-z])([XYZxyz])[-\s]?(\d{7})[-\s]?([A-Za-z])(?![\dA-Za-z])")
RE_IBAN = re.compile(r"(?<![A-Z0-9])([A-Z]{2}\d{2}(?: ?[A-Z0-9]){11,30})(?![A-Z0-9])")
RE_TARJETA = re.compile(r"(?<!\d)(\d(?:[ -]?\d){12,18})(?!\d)")
RE_ETIQUETAS_XML = re.compile(r"<[^>]+>")

# Claves de API y tokens, por el prefijo de cada proveedor
RE_CLAVE_API = re.compile(
    r"(?<![A-Za-z0-9_-])(?:"
    r"sk-(?:proj-|ant-)?[A-Za-z0-9_-]{20,}"  # OpenAI y Anthropic
    r"|(?:AKIA|ASIA)[0-9A-Z]{16}"  # AWS (identificador de clave de acceso)
    r"|(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{36,}"  # GitHub
    r"|github_pat_[A-Za-z0-9_]{50,}"  # GitHub (token de grano fino)
    r"|AIza[0-9A-Za-z_-]{35}"  # Google Cloud y Gemini
    r"|xox[abprs]-[A-Za-z0-9-]{10,}"  # Slack
    r")(?![A-Za-z0-9_-])"
)
RE_CLAVE_PRIVADA = re.compile(r"-----BEGIN (?:RSA |EC |DSA |OPENSSH |PGP |ENCRYPTED )?PRIVATE KEY-----")

# Ficheros de Office (docx, xlsx, pptx) que contienen el texto del documento
XML_OFFICE = re.compile(r"^(word/document|word/header\d*|word/footer\d*|xl/sharedStrings|ppt/slides/slide\d+)\.xml$")


# --- Validaciones ---------------------------------------------------------


def dni_valido(numero: str, letra: str) -> bool:
    return LETRAS_DNI[int(numero) % 23] == letra.upper()


def nie_valido(prefijo: str, numero: str, letra: str) -> bool:
    equivalente = {"X": "0", "Y": "1", "Z": "2"}[prefijo.upper()] + numero
    return dni_valido(equivalente, letra)


def iban_valido(iban: str) -> bool:
    iban = iban.replace(" ", "").upper()
    if not 15 <= len(iban) <= 34:
        return False
    if iban.startswith("ES") and len(iban) != 24:
        return False
    reordenado = iban[4:] + iban[:4]
    numerico = "".join(str(int(c, 36)) for c in reordenado)
    return int(numerico) % 97 == 1


def luhn_valido(numero: str) -> bool:
    digitos = [int(d) for d in re.sub(r"\D", "", numero)]
    if not 13 <= len(digitos) <= 19:
        return False
    suma = 0
    for i, d in enumerate(reversed(digitos)):
        if i % 2 == 1:
            d *= 2
            if d > 9:
                d -= 9
        suma += d
    return suma % 10 == 0


# --- Normalización y extracción de texto ----------------------------------


def normalizar(texto: str) -> str:
    """Minúsculas y sin tildes, para comparar palabras clave."""
    sin_tildes = unicodedata.normalize("NFKD", texto)
    return "".join(c for c in sin_tildes if not unicodedata.combining(c)).lower()


def _cadenas_json(valor) -> list[str]:
    if isinstance(valor, str):
        return [valor]
    if isinstance(valor, dict):
        return [s for v in valor.values() for s in _cadenas_json(v)]
    if isinstance(valor, list):
        return [s for v in valor for s in _cadenas_json(v)]
    return []


def _texto_office(contenido: bytes) -> tuple[str, int]:
    """Busca un documento de Office (ZIP) dentro del contenido y extrae su texto.

    Devuelve (texto, posición donde empieza el ZIP), o ("", -1) si no hay
    ningún documento legible.
    """
    inicio = contenido.find(b"PK\x03\x04")
    while inicio != -1:
        try:
            partes = []
            with zipfile.ZipFile(io.BytesIO(contenido[inicio:])) as z:
                for nombre in z.namelist():
                    if XML_OFFICE.match(nombre):
                        xml = z.read(nombre).decode("utf-8", errors="ignore")
                        partes.append(RE_ETIQUETAS_XML.sub(" ", xml))
            if partes:
                return "\n".join(partes), inicio  # solo se analiza el primer documento del envío
        except (zipfile.BadZipFile, KeyError, ValueError):
            pass
        inicio = contenido.find(b"PK\x03\x04", inicio + 4)
    return "", -1


def extraer_texto(contenido: bytes, tipo_contenido: str = "") -> str:
    """Convierte el cuerpo de una petición en texto analizable.

    Soporta texto plano, JSON (como los prompts de los chats web), formularios
    y documentos de Office adjuntos. Los PDF no se analizan (ver docs).
    """
    texto_office, inicio_zip = _texto_office(contenido) if b"PK\x03\x04" in contenido else ("", -1)
    if texto_office:
        # El ZIP se sustituye por su texto para no analizar dos veces lo mismo
        return contenido[:inicio_zip].decode("utf-8", errors="ignore") + "\n" + texto_office

    texto = contenido.decode("utf-8", errors="ignore")
    if "json" in tipo_contenido.lower() or texto.lstrip().startswith(("{", "[")):
        try:
            return "\n".join(_cadenas_json(json.loads(texto))) or texto
        except ValueError:
            pass
    return texto


# --- Detección ------------------------------------------------------------


def buscar_ibans(texto: str) -> list[tuple[int, int]]:
    """Posiciones (inicio, fin) de los IBAN válidos de un texto en mayúsculas.

    La expresión regular puede tragarse las palabras que siguen al IBAN
    ("... 1332 ANTES DEL LUNES"), así que se prueba desde el candidato más largo
    al más corto hasta dar con uno cuyos dígitos de control sean correctos.
    """
    encontrados = []
    for m in RE_IBAN.finditer(texto):
        # posiciones en el texto original de cada carácter que no es espacio
        posiciones = [m.start(1) + i for i, c in enumerate(m.group(1)) if c != " "]
        compacto = m.group(1).replace(" ", "")
        for longitud in range(len(compacto), 14, -1):
            if iban_valido(compacto[:longitud]):
                encontrados.append((posiciones[0], posiciones[longitud - 1] + 1))
                break
    return encontrados


def detectar(texto: str, palabras_clave: list[str] | None = None) -> dict[str, int]:
    """Cuenta los datos sensibles del texto. Devuelve {tipo: número de apariciones}."""
    resultado: dict[str, int] = {}

    def sumar(tipo: str, n: int) -> None:
        if n:
            resultado[tipo] = resultado.get(tipo, 0) + n

    sumar("dni", sum(1 for m in RE_DNI.finditer(texto) if dni_valido(*m.groups())))
    sumar("nie", sum(1 for m in RE_NIE.finditer(texto) if nie_valido(*m.groups())))

    mayusculas = texto.upper()
    ibans = buscar_ibans(mayusculas)
    sumar("iban", len(ibans))

    # Se tapan los IBAN antes de buscar tarjetas para no contar sus dígitos dos veces
    sin_ibans = mayusculas
    for inicio, fin in reversed(ibans):
        sin_ibans = sin_ibans[:inicio] + " " * (fin - inicio) + sin_ibans[fin:]
    sumar("tarjeta", sum(1 for m in RE_TARJETA.finditer(sin_ibans) if luhn_valido(m.group(1))))

    sumar("clave_api", len(RE_CLAVE_API.findall(texto)))
    sumar("clave_privada", len(RE_CLAVE_PRIVADA.findall(texto)))

    if palabras_clave:
        normalizado = normalizar(texto)
        for palabra in palabras_clave:
            patron = r"(?<!\w)" + re.escape(normalizar(palabra)) + r"(?!\w)"
            sumar("palabra_clave", len(re.findall(patron, normalizado)))

    return resultado
