"""Cámara simulada: genera las mismas observaciones que la percepción real a partir del mundo simulado.

Como la cámara real, no pone nombre a los objetos: los da como «objeto» con su tamaño aproximado. Solo las
personas conservan su clase. Un intruso que no es una persona (otro robot) es un objeto que se mueve.

También dibuja la vista en primera persona de la webcam (pared, suelo en perspectiva, marcas y objetos) para que
las fotos de las alertas de la simulación se parezcan a las reales.
"""
import math
import random

import cv2
import numpy as np

import config
from nucleo.geometria import a_robot, normalizar_angulo
from nucleo.tipos import MarcaVista, ObjetoVisto, Observacion
from vision.overlay import Lienzo, marco_vigilancia

ANCHO, ALTO = 640, 400
FOCAL = (ANCHO / 2) / math.tan(math.radians(config.CAMPO_VISION_GRADOS / 2))
HORIZONTE = ALTO // 2 - 20
MEDIDAS = {"mochila": (32, 45), "jarrón": (22, 38), "planta": (40, 65), "silla": (45, 90), "peluche": (30, 35),
           "persona": (50, 170), "robot": (34, 25)}
"""Ancho y alto típicos (cm) de cada clase, para dibujarlas a escala."""
COLORES = {"mochila": (40, 110, 200), "jarrón": (170, 110, 40), "planta": (60, 150, 60), "silla": (40, 70, 110),
           "peluche": (70, 120, 170), "persona": (60, 50, 50), "robot": (70, 70, 70)}


class PercepcionSimulada:
    def __init__(self, mundo, robot, ruido_distancia=0.03, ruido_rumbo=1.0, semilla=2):
        self.mundo = mundo
        self.robot = robot
        self.ruido_distancia = ruido_distancia
        self.ruido_rumbo = ruido_rumbo
        self.azar = random.Random(semilla)
        self.azar_tamano = random.Random(semilla + 1)

    def _tamano(self, clase):
        ancho, alto = MEDIDAS.get(clase, (30, 40))
        error = 1.0 + self.azar_tamano.gauss(0.0, 0.05)
        return ancho * error, alto * error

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
        _, _, theta = self._camara()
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
                ancho, alto = self._tamano(o.clase)
                objetos.append(ObjetoVisto(config.CLASE_OBJETO, medida[1], medida[0], 0.9, ancho_cm=ancho, alto_cm=alto))
        intruso = self.mundo.intruso
        if intruso and intruso.activo:
            medida = self._medir(intruso.x, intruso.y, config.ALCANCE_OBJETOS_CM)
            if medida:
                clase = "persona" if intruso.clase == "persona" else config.CLASE_OBJETO
                ancho, alto = self._tamano(intruso.clase)
                objetos.append(ObjetoVisto(clase, medida[1], medida[0], 0.9, en_movimiento=quieto,
                                           ancho_cm=ancho, alto_cm=alto))
        return Observacion(self.robot.ahora(), marcas, objetos)

    async def foto(self, titulo="VIGILANTE", resaltar=None):
        """Vista en primera persona con marco de cámara de seguridad y recuadros de detección (JPEG)."""
        from vision.percepcion import dibujar_objetos
        pose = self.robot.real
        lienzo = Lienzo(vista_en_primera_persona(self.mundo, pose))
        objetos = []
        for clase, caja, dist in cajas_visibles(self.mundo, pose):
            ancho, alto = MEDIDAS.get(clase, (30, 40))
            generica = "persona" if clase == "persona" else config.CLASE_OBJETO
            objetos.append(ObjetoVisto(generica, 0.0, dist, 0.9, caja, ancho_cm=ancho, alto_cm=alto))
        dibujar_objetos(lienzo, objetos, resaltar)
        marco_vigilancia(lienzo, f"{titulo} · SIMULACIÓN")
        ok, datos = cv2.imencode(".jpg", lienzo.terminar(), [cv2.IMWRITE_JPEG_QUALITY, 90])
        return datos.tobytes() if ok else None


def _proyectar(pose, x, y):
    """(u, distancia hacia delante) de un punto del suelo en la imagen, o None si está detrás o fuera."""
    adelante, izquierda = a_robot(pose, x, y)
    adelante -= config.CAMARA_A_CENTRO_CM
    if adelante <= 15:
        return None
    u = ANCHO / 2 - FOCAL * izquierda / adelante
    if u < -100 or u > ANCHO + 100:
        return None
    return u, adelante


def _entidades(mundo, pose):
    entidades = [(o.clase, o.x, o.y) for o in mundo.objetos_presentes()]
    if mundo.intruso and mundo.intruso.activo:
        entidades.append((mundo.intruso.clase, mundo.intruso.x, mundo.intruso.y))
    visibles = []
    for clase, x, y in entidades:
        proyeccion = _proyectar(pose, x, y)
        if proyeccion and mundo.hay_linea_de_vista(pose.x, pose.y, x, y):
            visibles.append((clase, x, y, *proyeccion))
    return sorted(visibles, key=lambda e: -e[4])


def cajas_visibles(mundo, pose):
    """Recuadros (clase, (x1, y1, x2, y2), distancia) de lo que se ve, de lejos a cerca, como los daría YOLO."""
    cajas = []
    for clase, x, y, u, z in _entidades(mundo, pose):
        ancho_cm, alto_cm = MEDIDAS.get(clase, (30, 40))
        base = HORIZONTE + FOCAL * config.CAMARA_ALTURA_CM / z
        w, h = FOCAL * ancho_cm / z, FOCAL * alto_cm / z
        cajas.append((clase, (u - w / 2, base - h, u + w / 2, base), math.hypot(*a_robot(pose, x, y))))
    return cajas


def _dibujar_objeto(imagen, clase, caja):
    x1, y1, x2, y2 = (int(v) for v in caja)
    w, h = x2 - x1, y2 - y1
    color = COLORES.get(clase, (90, 90, 90))
    cx = (x1 + x2) // 2
    cv2.ellipse(imagen, (cx, y2), (max(4, w // 2), max(2, h // 12)), 0, 0, 360, (95, 100, 105), -1, cv2.LINE_AA)
    if clase == "persona":
        cv2.circle(imagen, (cx, y1 + h // 10), max(3, h // 10), (90, 120, 160), -1, cv2.LINE_AA)
        cv2.rectangle(imagen, (x1 + w // 6, y1 + h // 5), (x2 - w // 6, y1 + int(h * 0.62)), color, -1)
        cv2.rectangle(imagen, (x1 + w // 4, y1 + int(h * 0.6)), (cx - 2, y2), (40, 40, 60), -1)
        cv2.rectangle(imagen, (cx + 2, y1 + int(h * 0.6)), (x2 - w // 4, y2), (40, 40, 60), -1)
    elif clase == "planta":
        cv2.rectangle(imagen, (x1 + w // 4, y1 + int(h * 0.6)), (x2 - w // 4, y2), (50, 80, 140), -1)
        for dx, dy, r in ((0, 0.35, 0.33), (-0.22, 0.45, 0.25), (0.22, 0.45, 0.25), (0, 0.15, 0.22)):
            cv2.circle(imagen, (int(cx + dx * w), int(y1 + dy * h)), max(3, int(r * w)), color, -1, cv2.LINE_AA)
    elif clase == "jarrón":
        cv2.ellipse(imagen, (cx, y1 + int(h * 0.62)), (max(3, w // 2), max(3, int(h * 0.36))), 0, 0, 360, color, -1,
                    cv2.LINE_AA)
        cv2.rectangle(imagen, (cx - w // 6, y1), (cx + w // 6, y1 + h // 3), color, -1)
    elif clase == "silla":
        grosor = max(2, w // 12)
        cv2.rectangle(imagen, (x1, y1 + int(h * 0.5)), (x2, y1 + int(h * 0.58)), color, -1)
        cv2.rectangle(imagen, (x1, y1), (x1 + grosor * 2, y1 + int(h * 0.55)), color, -1)
        for x in (x1, x2 - grosor):
            cv2.rectangle(imagen, (x, y1 + int(h * 0.55)), (x + grosor, y2), color, -1)
    elif clase == "peluche":
        cv2.circle(imagen, (cx, y1 + int(h * 0.68)), max(3, int(w * 0.45)), color, -1, cv2.LINE_AA)
        cv2.circle(imagen, (cx, y1 + int(h * 0.25)), max(3, int(w * 0.3)), color, -1, cv2.LINE_AA)
        for dx in (-0.25, 0.25):
            cv2.circle(imagen, (int(cx + dx * w), y1 + int(h * 0.05)), max(2, int(w * 0.12)), color, -1, cv2.LINE_AA)
    else:
        cv2.rectangle(imagen, (x1, y1 + h // 8), (x2, y2), color, -1)
        cv2.rectangle(imagen, (x1 + w // 4, y1), (x2 - w // 4, y1 + h // 5), color, 2)


def _dibujar_marca(imagen, pose, marca):
    proyeccion = _proyectar(pose, marca.x, marca.y)
    if not proyeccion:
        return
    u, z = proyeccion
    lado = int(FOCAL * config.LADO_MARCA_CM / z)
    centro_v = int(HORIZONTE - FOCAL * (40 - config.CAMARA_ALTURA_CM) / z)
    x1, y1 = int(u - lado / 2), centro_v - lado // 2
    cv2.rectangle(imagen, (x1 - 3, y1 - 3), (x1 + lado + 3, y1 + lado + 3), (255, 255, 255), -1)
    cv2.rectangle(imagen, (x1, y1), (x1 + lado, y1 + lado), (0, 0, 0), -1)
    celda = max(1, lado // 6)
    for i in range(1, 5):
        for j in range(1, 5):
            if (i * 7 + j * 3 + marca.id) % 3 == 0:
                cv2.rectangle(imagen, (x1 + i * celda, y1 + j * celda), (x1 + (i + 1) * celda, y1 + (j + 1) * celda),
                              (255, 255, 255), -1)


def vista_en_primera_persona(mundo, pose):
    """Lo que vería la webcam: pared, suelo con baldosas en perspectiva, marcas en las paredes y objetos."""
    filas = np.arange(ALTO)[:, None]
    pared = np.clip(np.array([215, 222, 228]) - 20 * filas / HORIZONTE, 0, 255)
    suelo = np.array([120, 132, 146]) + 30 * (filas - HORIZONTE) / (ALTO - HORIZONTE)
    imagen = np.where(filas < HORIZONTE, pared, suelo).astype(np.uint8)[:, None, :].repeat(ANCHO, axis=1)
    for i in range(-12, 13):
        cv2.line(imagen, (ANCHO // 2, HORIZONTE), (ANCHO // 2 + i * 120, ALTO), (110, 122, 135), 1, cv2.LINE_AA)
    for z in (60, 90, 140, 220, 380):
        v = int(HORIZONTE + FOCAL * config.CAMARA_ALTURA_CM / z)
        cv2.line(imagen, (0, v), (ANCHO, v), (112, 124, 137), 1, cv2.LINE_AA)
    cv2.line(imagen, (0, HORIZONTE), (ANCHO, HORIZONTE), (150, 150, 150), 2)
    for marca in mundo.marcas:
        if mundo.hay_linea_de_vista(pose.x, pose.y, marca.x, marca.y):
            _dibujar_marca(imagen, pose, marca)
    for clase, caja, _ in cajas_visibles(mundo, pose):
        _dibujar_objeto(imagen, clase, caja)
    return imagen
