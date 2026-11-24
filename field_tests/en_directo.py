"""Página web en directo con una imagen que se va actualizando (el mapa mientras se construye).

Se abre desde cualquier portátil o móvil de la misma red: http://<ip del portátil>:8001
Si no carga desde otro equipo, puede ser el cortafuegos de Windows (hay que permitir Python en redes privadas).
"""
import functools
import http.server
import socket
import threading
from pathlib import Path

PAGINA = """<!doctype html><html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>Mapa en directo</title>
<style>body{margin:0;background:#0f172a;color:#e2e8f0;font-family:system-ui,sans-serif;text-align:center}
h1{font-size:18px;margin:12px}img{max-width:100%;height:auto;background:#fff;border-radius:8px}
p{color:#94a3b8;font-size:13px}</style></head><body>
<h1>Robot vigilante · mapa en directo</h1><img id="m" src="mapa.png" alt="Mapa">
<p id="t">Se actualiza cada 2 s</p>
<script>setInterval(()=>{const i=new Image();i.onload=()=>{document.getElementById('m').src=i.src;
document.getElementById('t').textContent='Actualizado a las '+new Date().toLocaleTimeString()};
i.src='mapa.png?'+Date.now()},2000)</script></body></html>"""


class _Manejador(http.server.BaseHTTPRequestHandler):
    imagen = None

    def do_GET(self):
        ruta = self.path.split("?")[0]
        if ruta in ("/", "/index.html"):
            datos, tipo = PAGINA.encode("utf-8"), "text/html; charset=utf-8"
        elif ruta == "/mapa.png" and Path(self.imagen).exists():
            datos, tipo = Path(self.imagen).read_bytes(), "image/png"
        else:
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Type", tipo)
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(datos)

    def log_message(self, *_):
        pass


def ip_local():
    """IP del portátil en la red local (no envía nada: solo elige la interfaz de salida)."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


def servir_imagen(imagen, puerto=8001):
    """Sirve en segundo plano la página que muestra `imagen`. Devuelve la dirección para abrirla."""
    manejador = type("ManejadorImagen", (_Manejador,), {"imagen": str(imagen)})
    servidor = http.server.ThreadingHTTPServer(("0.0.0.0", puerto), functools.partial(manejador))
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    return f"http://{ip_local()}:{puerto}"
