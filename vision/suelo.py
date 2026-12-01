"""Objetos sin nombre: todo lo que sobresale del suelo.

Al arrancar, el robot aprende el color del suelo con la franja de abajo de la imagen, que es suelo libre justo
delante de él. Después, en cada columna de la imagen busca desde abajo el primer punto que ya no es suelo: ahí
empieza un objeto. Como la cámara está a una altura conocida, la fila de ese punto da la distancia (geometría del
suelo), y las columnas seguidas con distancias parecidas forman un mismo objeto. Su anchura en píxeles y su
distancia dan el ancho en centímetros; la parte de arriba, si se distingue del fondo, da el alto.

No hace falta saber qué es: basta con saber que hay algo, dónde está y cuánto mide. Es la detección de obstáculos
por apariencia con una sola cámara (Ulrich y Nourbakhsh, 2000).
"""
import math
from dataclasses import dataclass
from typing import Optional

import cv2
import numpy as np


@dataclass
class Bulto:
    """Algo apoyado en el suelo: recuadro en la imagen, posición desde la cámara y tamaño aproximado."""

    caja: tuple
    distancia: float
    rumbo: float
    adelante: float
    ancho_cm: float
    alto_cm: Optional[float]


class ModeloSuelo:
    """Color del suelo en el espacio Lab: a y b (el tono, que casi no cambia con las sombras) y L (la luz)."""

    def __init__(self, franja=0.12, margen_lateral=0.2, tolerancia=0.03, luz_minima=70):
        self.franja = franja
        # No aprende como suelo lo muy oscuro (L de Lab < luz_minima de 255): si un objeto negro cae en la
        # franja de abajo, no pasa a ser «suelo» (27/11, cuadrados negros en las salas).
        self.luz_minima = luz_minima
        self.margen_lateral = margen_lateral
        self.tolerancia = tolerancia
        self.olvidar()

    def olvidar(self):
        self.hist_ab = np.zeros((32, 32), np.float32)
        self.hist_l = np.zeros(16, np.float32)
        self.fotos = 0
        self._tablas = None

    @property
    def listo(self):
        return self.fotos > 0

    @staticmethod
    def _lab(imagen):
        return cv2.cvtColor(cv2.GaussianBlur(imagen, (5, 5), 0), cv2.COLOR_BGR2LAB)

    def aprender(self, imagen):
        """Añade al modelo la franja de abajo de la imagen (tiene que ser suelo libre)."""
        lab = self._lab(imagen)
        alto, ancho = lab.shape[:2]
        zona = lab[int(alto * (1 - self.franja)):, int(ancho * self.margen_lateral):int(ancho * (1 - self.margen_lateral))]
        zona = zona.reshape(-1, 3)
        claros = zona[zona[:, 0] >= self.luz_minima]
        if len(claros) > 0.3 * len(zona):
            zona = claros
        np.add.at(self.hist_ab, (zona[:, 1] >> 3, zona[:, 2] >> 3), 1)
        np.add.at(self.hist_l, zona[:, 0] >> 4, 1)
        self.fotos += 1
        self._tablas = None

    def suelo(self, imagen):
        """Máscara booleana del tamaño de la imagen: True donde se parece al suelo aprendido."""
        if self._tablas is None:
            ab = cv2.GaussianBlur(self.hist_ab, (3, 3), 0)
            luz = np.convolve(self.hist_l, [1, 2, 3, 2, 1], mode="same")
            tabla_luz = luz >= self.tolerancia * luz.max()
            # Si el suelo no es oscuro, lo casi negro nunca es suelo (30/11: el cuadrado negro de Da Vinci salía
            # a manchas porque el suavizado de la tabla de luz llegaba hasta los tonos oscuros)
            oscuros = self.luz_minima >> 4
            if self.hist_l[:oscuros].sum() < 0.01 * max(1.0, self.hist_l.sum()):
                tabla_luz[:oscuros] = False
            self._tablas = (ab >= self.tolerancia * ab.max(), tabla_luz)
        tabla_ab, tabla_luz = self._tablas
        lab = self._lab(imagen)
        return tabla_ab[lab[..., 1] >> 3, lab[..., 2] >> 3] & tabla_luz[lab[..., 0] >> 4]


def fila_horizonte(cy, fy, inclinacion_grados=0.0):
    """Fila de la imagen donde está el horizonte (lo que queda por debajo puede ser suelo)."""
    return cy - fy * math.tan(math.radians(inclinacion_grados))


def alto_en_fila(fila, adelante, cy, fy, altura_cm, inclinacion_grados=0.0):
    """Altura sobre el suelo (cm) del punto que se ve en esa fila, en un objeto a `adelante` cm de la cámara."""
    angulo = inclinacion_grados + math.degrees(math.atan2(fila - cy, fy))
    return altura_cm - adelante * math.tan(math.radians(angulo))


class DetectorSuelo:
    def __init__(self, modelo=None, alto_minimo_px=4, salto_relativo=0.12, hueco_max=3,
                 ancho_min_cm=4.0, ancho_max_cm=120.0, alcance_cm=300.0, alto_min_cm=0.0):
        self.modelo = modelo or ModeloSuelo()
        self.alto_min_cm = alto_min_cm
        self.alto_minimo_px = alto_minimo_px
        self.salto_relativo = salto_relativo
        self.hueco_max = hueco_max
        self.ancho_min_cm = ancho_min_cm
        self.ancho_max_cm = ancho_max_cm
        self.alcance_cm = alcance_cm
        self.mascara_suelo = None
        self.contacto = None

    def _agrupar(self, valido, adelante):
        """Columnas seguidas con distancias parecidas: [[columnas], ...]. Admite huecos de hueco_max columnas."""
        grupos, actual, hueco = [], None, 0
        for c in range(len(valido)):
            if valido[c]:
                z = adelante[c]
                if actual and abs(z - adelante[actual[-1]]) <= max(8.0, self.salto_relativo * z):
                    actual.append(c)
                else:
                    if actual:
                        grupos.append(actual)
                    actual = [c]
                hueco = 0
            elif actual:
                hueco += 1
                if hueco > self.hueco_max:
                    grupos.append(actual)
                    actual, hueco = None, 0
        if actual:
            grupos.append(actual)
        return grupos

    def _tapado(self, columna, paso, z, cercania, columnas=4):
        """True si justo al lado (hacia `paso`) hay algo más cerca: el objeto sigue por detrás y no se ve entero."""
        for i in range(columnas):
            c = columna + paso * i
            if 0 <= c < len(cercania) and cercania[c] < z - max(8.0, self.salto_relativo * z):
                return True
        return False

    def detectar(self, imagen, fx, fy, cx, cy, altura_cm, inclinacion_grados=0.0):
        """Lista de Bulto con lo que sobresale del suelo. Vacía hasta que el modelo del suelo ha aprendido algo."""
        if not self.modelo.listo:
            return []
        alto, ancho = imagen.shape[:2]
        inicio = int(math.ceil(fila_horizonte(cy, fy, inclinacion_grados) + 2))
        if inicio >= alto - 2:
            return []
        inicio = max(0, inicio)
        suelo = self.modelo.suelo(imagen)
        self.mascara_suelo = suelo
        obstaculo = (~suelo).astype(np.uint8)
        obstaculo[:inicio] = 0
        obstaculo = cv2.morphologyEx(obstaculo, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))

        k = self.alto_minimo_px
        firme = cv2.erode(obstaculo, np.ones((k, 1), np.uint8), anchor=(0, k - 1))[inicio:]
        hay = firme.any(axis=0)
        fila = np.where(hay, alto - 1 - np.argmax(firme[::-1], axis=0), -1)
        self.contacto = fila

        angulo = inclinacion_grados + np.degrees(np.arctan2(fila - cy, fy))
        valido = hay & (fila < alto - 2) & (angulo > 1.0)
        adelante = np.full(ancho, np.inf)
        adelante[valido] = altura_cm / np.tan(np.radians(angulo[valido]))
        valido &= adelante <= self.alcance_cm
        cercania = np.where(hay & (fila >= alto - 2), 0.0, adelante)

        bultos = []
        for columnas in self._agrupar(valido, adelante):
            c1, c2 = columnas[0], columnas[-1]
            if c1 <= 1 or c2 >= ancho - 2:
                continue
            z = float(np.median(adelante[columnas]))
            if self._tapado(c1 - 1, -1, z, cercania) or self._tapado(c2 + 1, 1, z, cercania):
                continue
            ancho_cm = (c2 - c1 + 1) * z / fx
            if not (self.ancho_min_cm <= ancho_cm <= self.ancho_max_cm) or c2 - c1 < 5:
                continue
            base = int(np.median(fila[columnas]))
            cimas = []
            for c in columnas:
                tramo = obstaculo[inicio:fila[c] + 1, c][::-1]
                libres = np.flatnonzero(tramo == 0)
                cimas.append(fila[c] - libres[0] + 1 if len(libres) else inicio)
            cima = int(np.percentile(cimas, 20))
            alto_cm = None
            if cima > inicio + 1:
                alto_cm = max(1.0, alto_en_fila(cima, z, cy, fy, altura_cm, inclinacion_grados))
                if alto_cm < self.alto_min_cm:
                    continue
            centro = (c1 + c2) / 2
            lateral = z * (centro - cx) / fx
            profundidad = min(15.0, max(3.0, ancho_cm / 2))
            distancia = math.hypot(z, lateral) + profundidad
            rumbo = math.degrees(math.atan2(-lateral, z))
            bultos.append(Bulto((c1, cima, c2 + 1, base + 1), distancia, rumbo, z, ancho_cm, alto_cm))
        return bultos
