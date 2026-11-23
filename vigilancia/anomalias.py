"""Detección de cambios: agrupa lo que se ve en una ronda y lo compara con las obras de referencia del gemelo.

No importa qué es cada cosa, solo dónde está: un objeto es nuevo si en la primera ronda no había nada a menos de
RADIO_MISMO_OBJETO_CM de ese punto, y una obra falta si en esta ronda no se ha visto nada en su sitio. El tamaño
se guarda (la mediana de todas las veces que se ha visto) para describirlo en el aviso.
"""
from dataclasses import dataclass, field
from statistics import median

from nucleo.geometria import distancia


@dataclass
class Avistamiento:
    """Un objeto visto varias veces en la misma ronda: guarda la media de sus posiciones y sus medidas."""

    clase: str
    x: float
    y: float
    veces: int = 1
    foto: bytes = None
    xs: list = field(default_factory=list)
    ys: list = field(default_factory=list)
    anchos: list = field(default_factory=list)
    altos: list = field(default_factory=list)

    def anadir(self, x, y, foto=None, ancho=None, alto=None):
        self.xs.append(x)
        self.ys.append(y)
        self.veces += 1
        self.x = sum(self.xs) / len(self.xs)
        self.y = sum(self.ys) / len(self.ys)
        if ancho:
            self.anchos.append(ancho)
        if alto:
            self.altos.append(alto)
        if foto is not None and self.foto is None:
            self.foto = foto

    @property
    def ancho(self):
        return median(self.anchos) if self.anchos else None

    @property
    def alto(self):
        return median(self.altos) if self.altos else None


class Acumulador:
    """Junta en un solo objeto las detecciones que caen a menos de `radio` cm, sea cual sea su clase."""

    def __init__(self, radio):
        self.radio = radio
        self.objetos = []

    def anadir(self, clase, x, y, foto=None, ancho=None, alto=None):
        cercanos = [o for o in self.objetos if distancia(o.x, o.y, x, y) <= self.radio]
        if cercanos:
            objeto = min(cercanos, key=lambda o: distancia(o.x, o.y, x, y))
            objeto.anadir(x, y, foto, ancho, alto)
            return objeto
        objeto = Avistamiento(clase, x, y, 1, foto, [x], [y], [ancho] if ancho else [], [alto] if alto else [])
        self.objetos.append(objeto)
        return objeto

    def confirmados(self, minimo):
        return [o for o in self.objetos if o.veces >= minimo]


def coincide(obra, x, y, radio):
    return distancia(obra.x, obra.y, x, y) <= radio


def es_nuevo(objeto, obras, radio):
    """True si no hay ninguna obra de referencia en el sitio del objeto."""
    return not any(coincide(o, objeto.x, objeto.y, radio) for o in obras)


def desaparecidas(obras, vistos, radio):
    """Obras de referencia en cuyo sitio no se ha visto nada en toda la ronda."""
    return [o for o in obras if not any(coincide(o, v.x, v.y, radio) for v in vistos)]
