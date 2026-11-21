"""Servidor web del visor 3D: sirve la página del visor, el gemelo.json actual, las fotos de las alertas y los informes.

Se puede abrir desde cualquier dispositivo de la misma red: http://<ip del portátil>:8000
"""
import functools
import http.server
import json
import mimetypes
import threading
from pathlib import Path
from urllib.parse import unquote

CARPETA_VISOR = Path(__file__).resolve().parent / "visor"
CARPETAS_DE_DATOS = ("avisos", "informes")


class Manejador(http.server.SimpleHTTPRequestHandler):
    carpeta_datos = None

    def _enviar(self, datos, tipo):
        self.send_response(200)
        self.send_header("Content-Type", tipo)
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(datos)

    def do_GET(self):
        ruta = unquote(self.path.split("?")[0])
        datos = Path(self.carpeta_datos).resolve()
        if ruta == "/gemelo.json":
            fichero = datos / "gemelo.json"
            self._enviar(fichero.read_bytes() if fichero.exists() else b"{}", "application/json; charset=utf-8")
            return
        partes = ruta.strip("/").split("/")
        if len(partes) == 2 and partes[0] in CARPETAS_DE_DATOS:
            fichero = (datos / partes[0] / partes[1]).resolve()
            if fichero.parent == (datos / partes[0]).resolve() and fichero.is_file():
                tipo = mimetypes.guess_type(fichero.name)[0] or "application/octet-stream"
                self._enviar(fichero.read_bytes(), tipo + ("; charset=utf-8" if tipo.startswith("text/") else ""))
                return
            self.send_error(404)
            return
        if ruta == "/informes.json":
            carpeta = datos / "informes"
            nombres = sorted(p.name for p in carpeta.glob("ronda_*.html")) if carpeta.exists() else []
            self._enviar(json.dumps(nombres).encode(), "application/json")
            return
        super().do_GET()

    def log_message(self, *_):
        pass


def crear_servidor(carpeta_datos, puerto=8000):
    manejador = functools.partial(type("ManejadorGemelo", (Manejador,), {"carpeta_datos": carpeta_datos}),
                                  directory=str(CARPETA_VISOR))
    return http.server.ThreadingHTTPServer(("0.0.0.0", puerto), manejador)


def servir_en_segundo_plano(carpeta_datos, puerto=8000):
    servidor = crear_servidor(carpeta_datos, puerto)
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    return servidor


if __name__ == "__main__":
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    import config
    print("Visor del gemelo en http://localhost:8000 (Ctrl+C para salir)")
    crear_servidor(config.DATOS).serve_forever()
