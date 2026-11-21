"""Percepción real con la webcam del portátil: marcas ArUco, objetos con YOLO y movimiento.

Devuelve las mismas observaciones (nucleo.tipos.Observacion) que la cámara simulada, así que el resto del
programa no sabe si está en el robot o en el simulador.
"""
import asyncio

import cv2

import config
from nucleo.tipos import MarcaVista, ObjetoVisto, Observacion
from vision import vision
from vision.detector import DetectorObjetos
from vision.geometria_camara import medir_objeto
from vision.movimiento import DetectorMovimiento


def _solapan(a, b):
    return not (a[2] < b[0] or b[2] < a[0] or a[3] < b[1] or b[3] < a[1])


class PercepcionCamara:
    def __init__(self, fuente=None, detector=None):
        cfg = vision.cargar_config()
        self.camara = vision.CamaraMovil(config.CAMARA_FUENTE if fuente is None else fuente).iniciar()
        self.calibracion = vision.cargar_calibracion(vision.CARPETA / cfg["calibracion"])
        self.detector = detector or DetectorObjetos(confianza=config.CONFIANZA_MINIMA)
        self.movimiento = DetectorMovimiento()
        self.ultima = None
        self.numero = 0
        self.cajas = []

    def _parametros(self, imagen):
        alto, ancho = imagen.shape[:2]
        calibracion = self.calibracion or vision.calibracion_aproximada(ancho, alto)
        return calibracion.para(ancho, alto)

    def _analizar(self, imagen, quieto):
        matriz, distorsion = self._parametros(imagen)
        fx, fy, cx, cy = matriz[0, 0], matriz[1, 1], matriz[0, 2], matriz[1, 2]
        marcas = [MarcaVista(m.id, m.distancia, m.rumbo, m.giro)
                  for m in vision.detectar_marcas(imagen, matriz, distorsion, config.LADO_MARCA_CM)]
        detecciones = self.detector.detectar(imagen)
        cambios = self.movimiento.detectar(imagen) if quieto else []
        if not quieto:
            self.movimiento.reiniciar()
        objetos = []
        for clase, confianza, caja in detecciones:
            rumbo, dist = medir_objeto(caja, clase, cx, cy, fx, fy, config.CAMARA_ALTURA_CM,
                                       config.CAMARA_INCLINACION_GRADOS)
            se_mueve = any(_solapan(caja, c) for c in cambios)
            objetos.append(ObjetoVisto(clase, rumbo, dist, confianza, caja, se_mueve))
        for caja in cambios:
            if not any(_solapan(caja, d[2]) for d in detecciones):
                rumbo, dist = medir_objeto(caja, "movimiento", cx, cy, fx, fy, config.CAMARA_ALTURA_CM,
                                           config.CAMARA_INCLINACION_GRADOS)
                objetos.append(ObjetoVisto("movimiento", rumbo, dist, 0.5, caja, True))
        self.cajas = [(o.clase, o.caja) for o in objetos]
        return marcas, objetos

    async def observar(self, quieto=True):
        imagen, self.numero = await asyncio.to_thread(self.camara.esperar_imagen, 5.0, self.numero)
        instante = asyncio.get_running_loop().time()
        if imagen is None:
            return Observacion(instante)
        self.ultima = imagen
        marcas, objetos = await asyncio.to_thread(self._analizar, imagen, quieto)
        return Observacion(instante, marcas, objetos)

    async def foto(self):
        """JPEG de la última imagen con los recuadros de lo detectado."""
        if self.ultima is None:
            return None
        imagen = self.ultima.copy()
        for clase, (x1, y1, x2, y2) in self.cajas:
            cv2.rectangle(imagen, (int(x1), int(y1)), (int(x2), int(y2)), (0, 0, 255), 2)
            cv2.putText(imagen, clase, (int(x1), max(15, int(y1) - 6)), cv2.FONT_HERSHEY_SIMPLEX, 0.6,
                        (0, 0, 255), 2, cv2.LINE_AA)
        ok, datos = cv2.imencode(".jpg", imagen)
        return datos.tobytes() if ok else None

    def cerrar(self):
        self.camara.detener()
