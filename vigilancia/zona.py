"""Zona vigilada: qué cuenta como parte del museo en un aula llena de cosas y de gente.

El museo no necesita paredes: es la zona descrita en museo.json (las salas). Todo lo que la cámara vea fuera de
ella se ignora: los compañeros que miran la demostración, las mochilas del resto de la clase o las marcas ArUco
de otros grupos. Si museo.json no define salas, no se filtra nada.
"""
import config
from vigilancia.localizacion import posicion_objeto


def en_zona(gemelo, punto, margen=None):
    """True si el punto (x, y) está dentro de las salas, con una tolerancia de MARGEN_ZONA_CM en los bordes."""
    if punto is None:
        return False
    margen = config.MARGEN_ZONA_CM if margen is None else margen
    return gemelo.dentro_del_museo(punto[0], punto[1], margen=-margen)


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
        if en_zona(gemelo, punto):
            resultado.append((objeto, punto))
    return resultado
