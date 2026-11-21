"""Cámara simulada: genera las mismas observaciones que la percepción real a partir del mundo simulado."""
import math
import random

import cv2
import numpy as np

import config
from nucleo.geometria import a_robot, normalizar_angulo
from nucleo.tipos import MarcaVista, ObjetoVisto, Observacion


class PercepcionSimulada:
    def __init__(self, mundo, robot, ruido_distancia=0.03, ruido_rumbo=1.0, semilla=2):
        self.mundo = mundo
        self.robot = robot
        self.ruido_distancia = ruido_distancia
        self.ruido_rumbo = ruido_rumbo
        self.azar = random.Random(semilla)

    def _camara(self):
        r = self.robot.real
        t = math.radians(r.theta)
        return r.x + config.CAMARA_A_CENTRO_CM * math.cos(t), r.y + config.CAMARA_A_CENTRO_CM * math.sin(t), r.theta

    def _medir(self, x, y, alcance):
        """(distancia, rumbo) desde la cámara si el punto está en el campo de visión y a la vista."""
        cx, cy, theta = self._camara()
        d = math.hypot(x - cx, y - cy)
        if d > alcance or d < 5:
            return None
        rumbo = normalizar_angulo(math.degrees(math.atan2(y - cy, x - cx)) - theta)
        if abs(rumbo) > config.CAMPO_VISION_GRADOS / 2:
            return None
        if not self.mundo.hay_linea_de_vista(cx, cy, x, y):
            return None
        d *= 1.0 + self.azar.gauss(0.0, self.ruido_distancia)
        rumbo += self.azar.gauss(0.0, self.ruido_rumbo)
        return d, rumbo

    async def observar(self, quieto=True):
        cx, cy, theta = self._camara()
        marcas = []
        for m in self.mundo.marcas:
            medida = self._medir(m.x, m.y, config.ALCANCE_MARCAS_CM)
            if medida is None:
                continue
            giro = normalizar_angulo(m.theta + 180.0 - theta)
            if abs(giro) > 60.0:
                continue
            marcas.append(MarcaVista(m.id, medida[0], medida[1], giro + self.azar.gauss(0.0, 1.0)))
        objetos = []
        for o in self.mundo.objetos_presentes():
            medida = self._medir(o.x, o.y, config.ALCANCE_OBJETOS_CM)
            if medida:
                objetos.append(ObjetoVisto(o.clase, medida[1], medida[0], 0.9))
        intruso = self.mundo.intruso
        if intruso and intruso.activo:
            medida = self._medir(intruso.x, intruso.y, config.ALCANCE_OBJETOS_CM)
            if medida:
                objetos.append(ObjetoVisto(intruso.clase, medida[1], medida[0], 0.9, en_movimiento=quieto))
        return Observacion(self.robot.ahora(), marcas, objetos)

    async def foto(self):
        """Imagen JPEG sintética con lo que hay delante: cada objeto es un rectángulo con su nombre."""
        alto, ancho = 360, 480
        imagen = np.full((alto, ancho, 3), (205, 200, 195), np.uint8)
        imagen[alto // 2:, :] = (150, 140, 130)
        pose = self.robot.real
        visibles = [(o.clase, o.x, o.y, (60, 120, 200)) for o in self.mundo.objetos_presentes()]
        if self.mundo.intruso and self.mundo.intruso.activo:
            visibles.append((self.mundo.intruso.clase, self.mundo.intruso.x, self.mundo.intruso.y, (40, 40, 220)))
        for clase, x, y, color in sorted(visibles, key=lambda v: -math.hypot(v[1] - pose.x, v[2] - pose.y)):
            adelante, izquierda = a_robot(pose, x, y)
            if adelante <= 10:
                continue
            rumbo = math.degrees(math.atan2(izquierda, adelante))
            if abs(rumbo) > config.CAMPO_VISION_GRADOS / 2:
                continue
            u = int(ancho / 2 - rumbo / (config.CAMPO_VISION_GRADOS / 2) * ancho / 2)
            tam = int(max(12, min(160, 6000 / adelante)))
            cv2.rectangle(imagen, (u - tam // 2, alto // 2 - tam), (u + tam // 2, alto // 2 + tam // 3), color, -1)
            cv2.putText(imagen, clase, (u - tam // 2, alto // 2 - tam - 6), cv2.FONT_HERSHEY_SIMPLEX, 0.5,
                        (20, 20, 20), 1, cv2.LINE_AA)
        cv2.putText(imagen, "SIMULACION", (10, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (60, 60, 60), 1, cv2.LINE_AA)
        ok, datos = cv2.imencode(".jpg", imagen)
        return datos.tobytes() if ok else None
