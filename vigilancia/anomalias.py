"""Detección de cambios: agrupa lo que se ve en una ronda y lo compara con las obras de referencia del gemelo."""
from dataclasses import dataclass, field

from nucleo.geometria import distancia


@dataclass
class Avistamiento:
    """Un objeto visto varias veces en la misma ronda: guarda la media de sus posiciones."""

    clase: str
    x: float
    y: float
    veces: int = 1
    foto: bytes = None
    xs: list = field(default_factory=list)
    ys: list = field(default_factory=list)

    def anadir(self, x, y, foto=None):
        self.xs.append(x)
        self.ys.append(y)
        self.veces += 1
        self.x = sum(self.xs) / len(self.xs)
        self.y = sum(self.ys) / len(self.ys)
        if foto is not None and self.foto is None:
            self.foto = foto


class Acumulador:
    """Junta en un solo objeto las detecciones de la misma clase que caen a menos de `radio` cm."""

    def __init__(self, radio):
        self.radio = radio
        self.objetos = []

    def anadir(self, clase, x, y, foto=None):
        for objeto in self.objetos:
            if objeto.clase == clase and distancia(objeto.x, objeto.y, x, y) <= self.radio:
                objeto.anadir(x, y, foto)
                return objeto
        objeto = Avistamiento(clase, x, y, 1, foto, [x], [y])
        self.objetos.append(objeto)
        return objeto

    def confirmados(self, minimo):
        return [o for o in self.objetos if o.veces >= minimo]


def coincide(obra, clase, x, y, radio):
    return obra.clase == clase and distancia(obra.x, obra.y, x, y) <= radio


def es_nuevo(objeto, obras, radio):
    """True si el objeto no corresponde a ninguna obra de referencia."""
    return not any(coincide(o, objeto.clase, objeto.x, objeto.y, radio) for o in obras)


def desaparecidas(obras, vistos, radio):
    """Obras de referencia que no se han visto en toda la ronda."""
    return [o for o in obras if not any(coincide(o, v.clase, v.x, v.y, radio) for v in vistos)]
