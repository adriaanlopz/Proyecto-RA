"""Gemelo digital en directo del robot real: lo que hace P17 se ve en el visor 3D (gemelo/visor) desde cualquier
dispositivo de la red, en http://<ip del portátil>:8000.

Escribe gemelo.json en datos/gemelo_robot como mucho cada 0,25 s (el visor lo lee cada 0,3 s y mueve el robot
suave entre lecturas) y copia las fotos de las alertas a datos/gemelo_robot/avisos para el panel.

El museo se decora en el visor con obras inventadas (dinosaurio, Gioconda, cuadros, columna de mármol): son solo
dibujo, el robot no las vigila ni las ve. Lo que sí detecta (posibles explosivos, robos, intrusos) sale como alerta.
"""
import shutil
import socket
import time
from pathlib import Path

import config
from gemelo.gemelo import Gemelo, Obra
from gemelo.servidor import servir_en_segundo_plano
from mapa.grafo import Grafo

CARPETA = config.DATOS / "gemelo_robot"
PUERTO = 8000

DECORACION = [
    # (nombre, clase, x, y, giro en grados hacia donde mira)
    ("Tyrannosaurus rex", "dinosaurio", 30, -112, -90),
    ("Fósil de tricerátops", "fosil", 100, -88, -90),
    ("Nido de huevos", "huevos", -12, -132, 0),
    ("La Gioconda", "gioconda", 370, 40, 180),
    ("Hombre de Vitruvio", "vitruvio", 318, -9, 90),
    ("Códice Atlántico", "codice", 350, 72, 180),
    ("La noche estrellada", "noche", 40, 153, -90),
    ("Composición en rojo, azul y amarillo", "mondrian", 190, 153, -90),
    ("Busto romano", "busto", 345, 135, 180),
]


def ip_local():
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("10.255.255.255", 1))
            return s.getsockname()[0]
    except OSError:
        return "localhost"


class GemeloDirecto:
    def __init__(self, museo, carpeta=CARPETA, puerto=PUERTO):
        self.carpeta = Path(carpeta)
        (self.carpeta / "avisos").mkdir(parents=True, exist_ok=True)
        obras = [Obra(f"D{i + 1}", nombre, clase, x, y, None, None, None, giro, True)
                 for i, (nombre, clase, x, y, giro) in enumerate(DECORACION)]
        for i, o in enumerate(museo.get("obstaculos", [])):
            obras.append(Obra(f"C{i + 1}", "Columna de mármol", "columna", o["x"], o["y"], None, o["radio"] * 2,
                              110.0, 0.0, True))
        self.gemelo = Gemelo(nombre="Museo de demostración · robot real", salas=museo.get("salas", []),
                             paredes=museo.get("paredes", []), grafo=Grafo(), obras=obras)
        self.gemelo.ronda = 1
        self.ultimo = 0.0
        self.rastro = []
        self.servidor = None
        try:
            self.servidor = servir_en_segundo_plano(self.carpeta, puerto)
        except OSError as error:
            print(f"[Visor 3D] No se ha podido abrir el puerto {puerto}: {error}")
        self.url = f"http://{ip_local()}:{puerto}"
        self.guardar()

    def guardar(self):
        self.gemelo.guardar(self.carpeta)
        self.ultimo = time.monotonic()

    def robot(self, pose, estado=None, bateria=None, forzar=False):
        self.gemelo.actualizar_robot(pose, estado, bateria)
        if forzar or time.monotonic() - self.ultimo > 0.25:
            self.guardar()

    def evento(self, texto):
        tipo = ("alerta" if texto.startswith(("🔴", "🟠")) else "persecucion" if "ersecuci" in texto or "ntruso" in texto
                else "aviso" if texto.startswith(("⚠", "Obstáculo", "Roce", "No ")) else "ok" if "coplad" in texto
                else "info")
        self.gemelo.registrar(texto, tipo=tipo)
        self.guardar()

    def alerta(self, tipo, x, y, descripcion, foto=None, ancho=None, alto=None, que=None):
        """tipo: «nuevo» (posible explosivo), «desaparecido» (posible robo) o «intruso»."""
        clase = {"nuevo": "objeto", "desaparecido": "obra", "intruso": "persona"}.get(tipo, "objeto")
        a = self.gemelo.nueva_anomalia(tipo, clase, x, y, descripcion, time.time(), ancho, alto, que)
        if foto and Path(str(foto)).exists():
            destino = self.carpeta / "avisos" / f"{a.id}_{Path(str(foto)).name}"
            shutil.copy(str(foto), destino)
            a.foto = f"avisos/{destino.name}"
        self.guardar()
        return a

    def intruso(self, x, y):
        self.rastro.append([round(x, 1), round(y, 1)])
        self.gemelo.intruso = {"x": round(x, 1), "y": round(y, 1), "rastro": self.rastro[-30:]}
        self.guardar()

    def cerrar(self, estado="Ronda terminada"):
        self.gemelo.robot["estado"] = estado
        self.guardar()
