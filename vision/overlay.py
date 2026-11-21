"""Marco de cámara de seguridad para las fotos de las alertas: barra con REC, título y hora, y recuadros de detección.

Las formas se dibujan con OpenCV y los textos con Pillow, porque OpenCV no sabe escribir tildes ni «ñ».
"""
import time
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROJO = (40, 40, 220)
AMBAR = (0, 190, 255)
BLANCO = (255, 255, 255)
NEGRO = (0, 0, 0)


@lru_cache(maxsize=8)
def fuente(tamano, negrita=False):
    candidatas = ["C:/Windows/Fonts/segoeuib.ttf" if negrita else "C:/Windows/Fonts/segoeui.ttf"]
    try:
        import matplotlib
        nombre = "DejaVuSans-Bold.ttf" if negrita else "DejaVuSans.ttf"
        candidatas.append(str(Path(matplotlib.get_data_path()) / "fonts" / "ttf" / nombre))
    except ImportError:
        pass
    for ruta in candidatas:
        if Path(ruta).exists():
            return ImageFont.truetype(ruta, tamano)
    return ImageFont.load_default()


class Lienzo:
    """Imagen BGR de OpenCV a la que se añaden textos; se pintan todos juntos al terminar."""

    def __init__(self, imagen):
        self.imagen = imagen
        self.textos = []

    def texto(self, texto, x, y, tamano=14, color=BLANCO, fondo=None, negrita=False):
        self.textos.append((texto, x, y, tamano, color, fondo, negrita))

    def medir(self, texto, tamano=14, negrita=False):
        caja = fuente(tamano, negrita).getbbox(texto)
        return caja[2] - caja[0], caja[3] - caja[1]

    def terminar(self):
        if not self.textos:
            return self.imagen
        pil = Image.fromarray(cv2.cvtColor(self.imagen, cv2.COLOR_BGR2RGB))
        dibujo = ImageDraw.Draw(pil)
        for texto, x, y, tamano, color, fondo, negrita in self.textos:
            f = fuente(tamano, negrita)
            if fondo is not None:
                caja = dibujo.textbbox((x, y), texto, font=f)
                dibujo.rounded_rectangle((caja[0] - 5, caja[1] - 3, caja[2] + 5, caja[3] + 3), radius=4,
                                         fill=tuple(reversed(fondo)))
            dibujo.text((x, y), texto, font=f, fill=tuple(reversed(color)))
        self.imagen[:] = cv2.cvtColor(np.array(pil), cv2.COLOR_RGB2BGR)
        return self.imagen


def marco_vigilancia(lienzo, titulo="VIGILANTE", instante=None):
    """Barra superior con «● REC», el título y la hora, y una barra inferior con la firma del equipo."""
    imagen = lienzo.imagen
    alto, ancho = imagen.shape[:2]
    capa = imagen.copy()
    cv2.rectangle(capa, (0, 0), (ancho, 30), NEGRO, -1)
    cv2.rectangle(capa, (0, alto - 22), (ancho, alto), NEGRO, -1)
    cv2.addWeighted(capa, 0.6, imagen, 0.4, 0, imagen)
    cv2.circle(imagen, (16, 15), 6, ROJO, -1, cv2.LINE_AA)
    lienzo.texto("REC", 28, 6, 14, BLANCO, negrita=True)
    lienzo.texto(titulo, 72, 6, 14)
    hora = time.strftime("%d/%m/%Y  %H:%M:%S", time.localtime(instante))
    lienzo.texto(hora, ancho - lienzo.medir(hora)[0] - 12, 6, 14)
    lienzo.texto("Robot vigilante · Equipo 05", 10, alto - 19, 12, (210, 210, 210))


def caja_deteccion(lienzo, caja, texto, color=AMBAR):
    """Recuadro con las esquinas marcadas y una etiqueta rellena encima, al estilo de los detectores de objetos."""
    imagen = lienzo.imagen
    alto, ancho = imagen.shape[:2]
    x1, y1, x2, y2 = (int(v) for v in caja)
    x1, x2 = max(0, x1), min(ancho - 1, x2)
    y1, y2 = max(31, y1), min(alto - 23, y2)
    if x2 <= x1 or y2 <= y1:
        return
    cv2.rectangle(imagen, (x1, y1), (x2, y2), color, 1, cv2.LINE_AA)
    largo = max(8, min(x2 - x1, y2 - y1) // 4)
    for (cx, cy), (dx, dy) in (((x1, y1), (1, 1)), ((x2, y1), (-1, 1)), ((x1, y2), (1, -1)), ((x2, y2), (-1, -1))):
        cv2.line(imagen, (cx, cy), (cx + dx * largo, cy), color, 3, cv2.LINE_AA)
        cv2.line(imagen, (cx, cy), (cx, cy + dy * largo), color, 3, cv2.LINE_AA)
    w, h = lienzo.medir(texto, 13, True)
    y_texto = y1 - h - 9 if y1 - h - 12 > 31 else y1 + 6
    x_texto = max(6, min(x1 + 5, ancho - w - 10))
    lienzo.texto(texto, x_texto, y_texto, 13, NEGRO if color == AMBAR else BLANCO, fondo=color, negrita=True)
