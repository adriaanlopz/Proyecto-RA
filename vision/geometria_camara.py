"""Geometría de la cámara: rumbo y distancia de un objeto a partir de su recuadro en la imagen.

Si el objeto está apoyado en el suelo, la fila de su borde inferior da la distancia, porque se conoce la altura
de la cámara: cuanto más abajo aparece en la imagen, más cerca está. Si no se puede (el borde está por encima
del horizonte), se estima con la altura típica de su clase.
"""
import math

ALTURAS_TIPICAS_CM = {"persona": 170.0, "mochila": 45.0, "maleta": 60.0, "bolso": 30.0, "silla": 90.0,
                      "jarrón": 30.0, "planta": 50.0, "peluche": 30.0, "botella": 25.0, "reloj": 30.0}


def rumbo_pixel(u, cx, fx):
    """Rumbo (grados, positivo a la izquierda) de la columna u de la imagen."""
    return math.degrees(math.atan2(-(u - cx), fx))


def distancia_suelo(u, v, cx, cy, fx, fy, altura_cm, inclinacion_grados=0.0):
    """(distancia cm, rumbo grados) de un punto del suelo que aparece en el píxel (u, v), o None."""
    angulo = inclinacion_grados + math.degrees(math.atan2(v - cy, fy))
    if angulo <= 1.0:
        return None
    adelante = altura_cm / math.tan(math.radians(angulo))
    lateral = adelante * (u - cx) / fx
    return math.hypot(adelante, lateral), math.degrees(math.atan2(-lateral, adelante))


def distancia_por_altura(alto_px, fy, altura_real_cm):
    if alto_px <= 0:
        return None
    return fy * altura_real_cm / alto_px


def medir_objeto(caja, clase, cx, cy, fx, fy, altura_cm, inclinacion_grados=0.0, media_profundidad_cm=10.0):
    """(rumbo, distancia) desde la cámara de un objeto con recuadro (x1, y1, x2, y2)."""
    x1, y1, x2, y2 = caja
    rumbo = rumbo_pixel((x1 + x2) / 2, cx, fx)
    suelo = distancia_suelo((x1 + x2) / 2, y2, cx, cy, fx, fy, altura_cm, inclinacion_grados)
    if suelo is not None:
        return rumbo, suelo[0] + media_profundidad_cm
    altura = ALTURAS_TIPICAS_CM.get(clase)
    return rumbo, distancia_por_altura(y2 - y1, fy, altura) if altura else None
