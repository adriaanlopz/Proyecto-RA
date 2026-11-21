"""Mundo simulado: paredes, marcas ArUco, objetos y un intruso que se mueve."""
import math
from dataclasses import dataclass, field

from nucleo.geometria import corte_rayo_circulo, corte_rayo_segmento, distancia, segmentos_se_cortan


@dataclass
class MarcaMundo:
    id: int
    x: float
    y: float
    theta: float


@dataclass
class ObjetoMundo:
    nombre: str
    clase: str
    x: float
    y: float
    radio: float = 15.0
    presente: bool = True


@dataclass
class Intruso:
    """Persona u otro robot que recorre una lista de puntos a velocidad constante mientras está activo."""

    clase: str
    puntos: list
    velocidad: float = 15.0
    radio: float = 20.0
    activo: bool = False
    x: float = 0.0
    y: float = 0.0
    tramo: int = 0

    def activar(self):
        self.activo = True
        self.x, self.y = self.puntos[0]
        self.tramo = 0

    def avanzar(self, dt):
        if not self.activo:
            return
        if self.tramo >= len(self.puntos) - 1:
            self.activo = False
            return
        tx, ty = self.puntos[self.tramo + 1]
        d = distancia(self.x, self.y, tx, ty)
        paso = self.velocidad * dt
        if d <= paso:
            self.x, self.y = tx, ty
            self.tramo += 1
        else:
            self.x += (tx - self.x) * paso / d
            self.y += (ty - self.y) * paso / d


@dataclass
class Mundo:
    paredes: list = field(default_factory=list)
    marcas: list = field(default_factory=list)
    objetos: list = field(default_factory=list)
    intruso: Intruso = None
    base: tuple = (0.0, 0.0)

    def objetos_presentes(self):
        return [o for o in self.objetos if o.presente]

    def objeto(self, nombre):
        return next(o for o in self.objetos if o.nombre == nombre)

    def hay_linea_de_vista(self, ax, ay, bx, by):
        """True si ninguna pared corta el segmento. Se acorta 2 cm para que una marca pegada a su pared se vea."""
        d = distancia(ax, ay, bx, by)
        if d > 2.0:
            bx, by = bx - (bx - ax) * 2.0 / d, by - (by - ay) * 2.0 / d
        return not any(segmentos_se_cortan((ax, ay), (bx, by), (p[0], p[1]), (p[2], p[3])) for p in self.paredes)

    def rayo(self, ox, oy, angulo, alcance):
        """Distancia al primer obstáculo (pared, objeto o intruso) en una dirección, hasta el alcance."""
        mejor = alcance
        for pared in self.paredes:
            d = corte_rayo_segmento(ox, oy, angulo, pared)
            if d is not None and d < mejor:
                mejor = d
        circulos = [(o.x, o.y, o.radio) for o in self.objetos_presentes()]
        if self.intruso and self.intruso.activo:
            circulos.append((self.intruso.x, self.intruso.y, self.intruso.radio))
        for cx, cy, r in circulos:
            if abs(distancia(ox, oy, cx, cy) - r) > mejor:
                continue
            d = corte_rayo_circulo(ox, oy, angulo, cx, cy, r)
            if d is not None and d < mejor:
                mejor = d
        return mejor

    def colisiona(self, x, y, radio):
        for x1, y1, x2, y2 in self.paredes:
            if _distancia_a_segmento(x, y, x1, y1, x2, y2) < radio:
                return True
        for o in self.objetos_presentes():
            if distancia(x, y, o.x, o.y) < radio + o.radio:
                return True
        return False

    def avanzar(self, dt):
        if self.intruso:
            self.intruso.avanzar(dt)


def _distancia_a_segmento(px, py, x1, y1, x2, y2):
    dx, dy = x2 - x1, y2 - y1
    largo = dx * dx + dy * dy
    if largo == 0:
        return math.hypot(px - x1, py - y1)
    t = max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / largo))
    return math.hypot(px - (x1 + t * dx), py - (y1 + t * dy))
