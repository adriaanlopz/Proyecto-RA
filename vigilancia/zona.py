"""Zona vigilada: qué cuenta como parte del museo en un aula llena de cosas y de gente.

El museo no necesita paredes: es la zona descrita en museo.json (las salas). Todo lo que la cámara vea fuera de
ella se ignora: los compañeros que miran la demostración, las mochilas del resto de la clase o las marcas ArUco
de otros grupos. Si museo.json no define salas, no se filtra nada.
"""
import math

import config
from vigilancia.localizacion import posicion_objeto


def en_zona(gemelo, punto, margen=None):
    """True si el punto (x, y) está dentro de las salas, con una tolerancia de MARGEN_ZONA_CM en los bordes."""
    if punto is None:
        return False
    margen = config.MARGEN_ZONA_CM if margen is None else margen
    return gemelo.dentro_del_museo(punto[0], punto[1], margen=-margen)


def _distancia_a_segmento(px, py, x1, y1, x2, y2):
    dx, dy = x2 - x1, y2 - y1
    largo = dx * dx + dy * dy
    t = 0.0 if largo == 0 else max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / largo))
    return math.hypot(px - (x1 + t * dx), py - (y1 + t * dy))


def junto_a_pared(gemelo, punto, distancia=None):
    """True si el punto está pegado a una pared de museo.json: lo que se ve ahí es la base de la pared, no una obra."""
    distancia = config.DISTANCIA_PARED_CM if distancia is None else distancia
    return any(_distancia_a_segmento(punto[0], punto[1], *p[:4]) < distancia for p in gemelo.paredes)


def marca_propia(id_marca):
    return id_marca in config.MARCAS_PROPIAS


def intrusos_en_zona(gemelo, pose, observacion):
    """[(objeto, punto)] de las personas o movimientos que están dentro del museo."""
    resultado = []
    for objeto in observacion.intrusos(config.CLASES_INTRUSO):
        punto = posicion_objeto(pose, objeto, config.CAMARA_A_CENTRO_CM)
        if en_zona(gemelo, punto):
            resultado.append((objeto, punto))
    return resultado


def objetos_cerca_de(gemelo, pose, observacion, punto, radio):
    """[(objeto, punto)] de los objetos quietos a menos de `radio` cm de `punto` que no son obras, del más cercano
    al más lejano.

    Sirve para seguir a un intruso sin nombre (otro robot): cuando el vigilante se mueve ya no puede ver movimiento,
    así que se queda con el objeto que está donde vio al intruso por última vez.
    """
    from nucleo.geometria import distancia
    candidatos = [(o, p) for o, p in objetos_vigilados(gemelo, pose, observacion)
                  if distancia(*p, *punto) <= radio and
                  not any(distancia(obra.x, obra.y, *p) <= config.RADIO_MISMO_OBJETO_CM for obra in gemelo.obras)]
    return sorted(candidatos, key=lambda c: distancia(*c[1], *punto))


def objetos_vigilados(gemelo, pose, observacion):
    """[(objeto, punto)] de los objetos quietos de clases vigiladas que están dentro del museo."""
    resultado = []
    for objeto in observacion.objetos_quietos(config.CLASES_INTRUSO):
        if objeto.clase in config.CLASES_IGNORADAS:
            continue
        punto = posicion_objeto(pose, objeto, config.CAMARA_A_CENTRO_CM)
        if en_zona(gemelo, punto) and not junto_a_pared(gemelo, punto):
            resultado.append((objeto, punto))
    return resultado
