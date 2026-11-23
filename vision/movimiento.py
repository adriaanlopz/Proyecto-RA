"""Detección de movimiento por diferencia entre imágenes seguidas.

Solo vale con el robot quieto: si el robot se mueve, se mueve toda la imagen. Sirve para detectar intrusos que
no tienen nombre, como otro robot. Si cambia casi toda la imagen (la cámara aún se balancea o ajusta la luz), no
se cuenta como movimiento.
"""
import cv2


class DetectorMovimiento:
    def __init__(self, umbral=25, area_minima=600, cambio_global=0.3):
        self.umbral = umbral
        self.area_minima = area_minima
        self.cambio_global = cambio_global
        self.anterior = None

    def reiniciar(self):
        self.anterior = None

    def detectar(self, imagen):
        """Recuadros (x1, y1, x2, y2) de las zonas que han cambiado desde la imagen anterior."""
        gris = cv2.GaussianBlur(cv2.cvtColor(imagen, cv2.COLOR_BGR2GRAY), (21, 21), 0)
        anterior, self.anterior = self.anterior, gris
        if anterior is None or anterior.shape != gris.shape:
            return []
        diferencia = cv2.absdiff(anterior, gris)
        _, mascara = cv2.threshold(diferencia, self.umbral, 255, cv2.THRESH_BINARY)
        if cv2.countNonZero(mascara) > self.cambio_global * mascara.size:
            return []
        mascara = cv2.dilate(mascara, None, iterations=2)
        contornos, _ = cv2.findContours(mascara, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        cajas = []
        for c in contornos:
            if cv2.contourArea(c) >= self.area_minima:
                x, y, w, h = cv2.boundingRect(c)
                cajas.append((x, y, x + w, y + h))
        return cajas
