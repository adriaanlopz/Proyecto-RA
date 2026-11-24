"""Ruta enseñada: dónde se guarda, cómo se lee y la vista en directo que comparten P13 (enseñar) y P14 (repetir).

La ruta es la lista de puntos (x, y, rumbo) por los que pasó el robot cuando lo llevaste con el teclado, más las
marcas de cada sitio («Sala de los dinosaurios», «Sala de Da Vinci», «Punto de recalibrado»). Origen: el robot recién
salido de la base, mirando hacia la sala, igual que en el resto de pruebas del circuito.
"""
import asyncio
import json
import shutil
import time

import cv2

import config
from field_tests.en_directo import servir_imagen
from field_tests.plano_circuito import dibujar
from vision.overlay import Lienzo

FICHERO_RUTA = config.RAIZ / "rutas" / "ruta_museo.json"
VENTANA = "Robot vigilante (haz clic aqui para usar las teclas)"


def guardar_ruta(puntos, marcas, final, fichero=FICHERO_RUTA):
    fichero.parent.mkdir(parents=True, exist_ok=True)
    if fichero.exists():
        shutil.copy(fichero, fichero.with_name(fichero.stem + "_anterior.json"))
    datos = {
        "creada": time.strftime("%d/%m/%Y %H:%M"),
        "origen": "El robot recién salido de la base, mirando hacia la sala (x = 0, y = 0, rumbo 0).",
        "final": final,
        "puntos": [{"x": round(x, 1), "y": round(y, 1), "theta": round(t, 1)} for x, y, t in puntos],
        "marcas": marcas,
    }
    fichero.write_text(json.dumps(datos, ensure_ascii=False, indent=2), encoding="utf-8")
    return fichero


def leer_ruta(fichero=FICHERO_RUTA):
    if not fichero.exists():
        return None
    return json.loads(fichero.read_text(encoding="utf-8"))


class Vista:
    """El plano en directo: en una ventana del portátil (que también recoge las teclas) y en la web del puerto 8001."""

    def __init__(self, museo, titulo, leyenda=(), ventana=True):
        self.museo = museo
        self.titulo = titulo
        self.leyenda = list(leyenda)
        self.ventana = ventana
        self.imagen = config.DATOS / "recorridos" / "mapa_en_directo.png"
        self.imagen.parent.mkdir(parents=True, exist_ok=True)
        dibujar(museo, self.imagen, titulo=titulo)
        self.url = servir_imagen(self.imagen)
        self.ultimo = -1e9
        self.marco = None
        self.mensaje = ""

    def _con_leyenda(self, imagen):
        alto, ancho = imagen.shape[:2]
        filas = self.leyenda + ([self.mensaje] if self.mensaje else [])
        banda = 26 * len(filas) + 10
        lienzo = Lienzo(cv2.copyMakeBorder(imagen, 0, banda, 0, 0, cv2.BORDER_CONSTANT, value=(30, 23, 15)))
        for i, fila in enumerate(filas):
            color = (90, 200, 250) if fila is self.mensaje else (235, 235, 235)
            lienzo.texto(fila, 12, alto + 8 + 26 * i, 15, color)
        return lienzo.terminar()

    async def actualizar(self, ahora, forzar=False, **capas):
        if forzar or ahora - self.ultimo >= 1.0:
            self.ultimo = ahora
            await asyncio.to_thread(dibujar, self.museo, self.imagen, titulo=self.titulo, **capas)
            if self.ventana:
                self.marco = self._con_leyenda(cv2.imread(str(self.imagen)))
        if self.ventana and self.marco is not None:
            cv2.imshow(VENTANA, self.marco)

    def tecla(self):
        return cv2.waitKeyEx(1) if self.ventana else -1

    def cerrar(self):
        if self.ventana:
            cv2.destroyAllWindows()
