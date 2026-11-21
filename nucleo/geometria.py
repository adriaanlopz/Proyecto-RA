"""Funciones geométricas en el plano del suelo (cm y grados)."""
import math

from nucleo.tipos import Pose


def normalizar_angulo(grados):
    """Lleva un ángulo al intervalo (-180, 180]."""
    grados = (grados + 180.0) % 360.0 - 180.0
    return 180.0 if grados == -180.0 else grados


def distancia(ax, ay, bx, by):
    return math.hypot(bx - ax, by - ay)


def relativa_desde_camara(dist, rumbo, camara_a_centro):
    """Convierte una medida de la cámara (distancia y rumbo) en (adelante, izquierda) desde el centro del robot."""
    r = math.radians(rumbo)
    return dist * math.cos(r) + camara_a_centro, dist * math.sin(r)


def a_mapa(pose, adelante, izquierda):
    """Punto del mapa que está a (adelante, izquierda) del robot en la pose dada."""
    t = math.radians(pose.theta)
    return (pose.x + adelante * math.cos(t) - izquierda * math.sin(t),
            pose.y + adelante * math.sin(t) + izquierda * math.cos(t))


def a_robot(pose, x, y):
    """Coordenadas (adelante, izquierda) de un punto del mapa vistas desde el robot."""
    t = math.radians(pose.theta)
    dx, dy = x - pose.x, y - pose.y
    return dx * math.cos(t) + dy * math.sin(t), -dx * math.sin(t) + dy * math.cos(t)


def rumbo_hacia(pose, x, y):
    """Ángulo (grados) que tiene que girar el robot para mirar al punto (x, y)."""
    return normalizar_angulo(math.degrees(math.atan2(y - pose.y, x - pose.x)) - pose.theta)


def punto_visto_en_mapa(pose, dist, rumbo, camara_a_centro):
    """Posición en el mapa de algo que la cámara ve a una distancia y un rumbo dados."""
    adelante, izquierda = relativa_desde_camara(dist, rumbo, camara_a_centro)
    return a_mapa(pose, adelante, izquierda)


def marca_en_mapa(pose, marca, camara_a_centro):
    """Pose (x, y, theta) en el mapa de una marca vista desde el robot.

    theta es la dirección hacia la que mira la marca (de la marca hacia quien la ve de frente).
    """
    x, y = punto_visto_en_mapa(pose, marca.distancia, marca.rumbo, camara_a_centro)
    return x, y, normalizar_angulo(pose.theta - 180.0 + marca.giro)


def elegir_giro(marca, marca_theta, theta_aprox):
    """De las soluciones posibles del giro de la marca, la que da un rumbo más parecido al que se estima."""
    candidatos = [marca.giro, *marca.giros] if marca.giros else [marca.giro]
    if theta_aprox is None:
        return marca.giro
    return min(candidatos, key=lambda g: abs(normalizar_angulo(marca_theta + 180.0 - g - theta_aprox)))


def pose_desde_marca(marca, marca_x, marca_y, marca_theta, camara_a_centro, theta_aprox=None):
    """Pose del robot en el mapa a partir de una marca conocida (misma fórmula que vision.pose_robot).

    Con theta_aprox (el rumbo que cree tener el robot) se resuelve la ambigüedad de las marcas planas.
    """
    theta = normalizar_angulo(marca_theta + 180.0 - elegir_giro(marca, marca_theta, theta_aprox))
    t = math.radians(theta)
    r = math.radians(marca.rumbo)
    z = marca.distancia * math.cos(r)
    x_cam_lateral = -marca.distancia * math.sin(r)
    fx, fy = math.cos(t), math.sin(t)
    dx, dy = math.sin(t), -math.cos(t)
    cam_x = marca_x - (z * fx + x_cam_lateral * dx)
    cam_y = marca_y - (z * fy + x_cam_lateral * dy)
    return Pose(cam_x - camara_a_centro * fx, cam_y - camara_a_centro * fy, theta)


def punto_ante_marca(marca_x, marca_y, marca_theta, separacion):
    """Punto del suelo situado delante de una marca, a la separación dada."""
    t = math.radians(marca_theta)
    return marca_x + separacion * math.cos(t), marca_y + separacion * math.sin(t)


def segmentos_se_cortan(p1, p2, p3, p4):
    """True si el segmento p1-p2 corta al segmento p3-p4."""
    def orientacion(a, b, c):
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])

    d1, d2 = orientacion(p3, p4, p1), orientacion(p3, p4, p2)
    d3, d4 = orientacion(p1, p2, p3), orientacion(p1, p2, p4)
    return ((d1 > 0) != (d2 > 0)) and ((d3 > 0) != (d4 > 0))


def corte_rayo_segmento(ox, oy, angulo, segmento):
    """Distancia desde (ox, oy) hasta el segmento en la dirección del ángulo, o None si no lo corta."""
    x1, y1, x2, y2 = segmento
    t = math.radians(angulo)
    dx, dy = math.cos(t), math.sin(t)
    sx, sy = x2 - x1, y2 - y1
    den = dx * sy - dy * sx
    if abs(den) < 1e-9:
        return None
    u = ((x1 - ox) * sy - (y1 - oy) * sx) / den
    v = ((x1 - ox) * dy - (y1 - oy) * dx) / den
    if u >= 0 and 0 <= v <= 1:
        return u
    return None


def corte_rayo_circulo(ox, oy, angulo, cx, cy, radio):
    """Distancia desde (ox, oy) hasta un círculo en la dirección del ángulo, o None si no lo corta."""
    t = math.radians(angulo)
    dx, dy = math.cos(t), math.sin(t)
    fx, fy = ox - cx, oy - cy
    b = fx * dx + fy * dy
    c = fx * fx + fy * fy - radio * radio
    disc = b * b - c
    if disc < 0:
        return None
    raiz = math.sqrt(disc)
    for u in (-b - raiz, -b + raiz):
        if u >= 0:
            return u
    return None
