"""Servidor web del visor 3D: sirve la página del visor y el gemelo.json actual.

Se puede abrir desde cualquier dispositivo de la misma red: http://<ip del portátil>:8000
"""
import functools
import http.server
import threading
from pathlib import Path

CARPETA_VISOR = Path(__file__).resolve().parent / "visor"


class Manejador(http.server.SimpleHTTPRequestHandler):
    carpeta_datos = None

    def do_GET(self):
        if self.path.split("?")[0] == "/gemelo.json":
            ruta = Path(self.carpeta_datos) / "gemelo.json"
            datos = ruta.read_bytes() if ruta.exists() else b"{}"
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(datos)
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
