import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from comun.envio import Emisor


@pytest.fixture
def hec_falso():
    """Servidor HTTP local que imita el HTTP Event Collector de Splunk."""
    recibidas = []

    class Manejador(BaseHTTPRequestHandler):
        def do_POST(self):
            longitud = int(self.headers["Content-Length"])
            recibidas.append(
                {
                    "ruta": self.path,
                    "auth": self.headers["Authorization"],
                    "cuerpo": json.loads(self.rfile.read(longitud)),
                }
            )
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b'{"text":"Success","code":0}')

        def log_message(self, *args):
            pass

    servidor = HTTPServer(("127.0.0.1", 0), Manejador)
    hilo = threading.Thread(target=servidor.serve_forever, daemon=True)
    hilo.start()
    yield f"http://127.0.0.1:{servidor.server_port}", recibidas
    servidor.shutdown()


def test_envio_a_splunk_hec(hec_falso):
    url, recibidas = hec_falso
    emisor = Emisor(hec_url=url, hec_token="token-de-prueba", indice="shadowai", host="sensor-1")
    assert emisor.enviar({"ts": 1700000000, "servicio": "chatgpt"}, "shadowai:dns")

    peticion = recibidas[0]
    assert peticion["ruta"] == "/services/collector/event"
    assert peticion["auth"] == "Splunk token-de-prueba"
    assert peticion["cuerpo"] == {
        "time": 1700000000,
        "host": "sensor-1",
        "index": "shadowai",
        "sourcetype": "shadowai:dns",
        "event": {"ts": 1700000000, "servicio": "chatgpt"},
    }


def test_sin_splunk_los_eventos_van_a_jsonl(tmp_path, capsys):
    fichero = tmp_path / "salida" / "dns.jsonl"
    emisor = Emisor(fichero_jsonl=fichero)
    assert emisor.enviar({"servicio": "claude"}, "shadowai:dns")
    assert emisor.enviar({"servicio": "gemini"}, "shadowai:dns")

    lineas = [json.loads(linea) for linea in fichero.read_text(encoding="utf-8").splitlines()]
    assert [e["servicio"] for e in lineas] == ["claude", "gemini"]
    assert all(e["sourcetype"] == "shadowai:dns" for e in lineas)
    assert "claude" in capsys.readouterr().out


def test_splunk_caido_no_detiene_el_sensor(tmp_path):
    fichero = tmp_path / "dns.jsonl"
    emisor = Emisor(hec_url="http://127.0.0.1:9", hec_token="x", fichero_jsonl=fichero, timeout=0.5)
    # El envío a Splunk falla, pero el evento queda guardado en el fichero
    assert emisor.enviar({"servicio": "claude"}, "shadowai:dns")
    assert fichero.exists()
