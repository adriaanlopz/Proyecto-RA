"""Tipos de datos que intercambian los módulos: poses, marcas vistas, objetos vistos y observaciones."""
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class Pose:
    """Posición (cm) y orientación (grados, 0 = eje x, positivo a la izquierda) en un sistema de referencia."""

    x: float
    y: float
    theta: float

    def como_tupla(self):
        return self.x, self.y, self.theta


@dataclass
class MarcaVista:
    """Marca ArUco vista por la cámara, medida desde la cámara.

    distancia: cm desde la cámara. rumbo: grados, positivo si la marca está a la izquierda.
    giro: orientación de la marca respecto a la cámara (0 si se ve de frente), como en vision.pose_robot.
    """

    id: int
    distancia: float
    rumbo: float
    giro: float = 0.0
    giros: tuple = ()
    """Todas las soluciones del giro: una marca plana vista de lejos tiene dos poses posibles (ambigüedad IPPE)."""


@dataclass
class ObjetoVisto:
    """Objeto detectado en la imagen, medido desde la cámara.

    clase: «objeto» (algo que sobresale del suelo, sin nombre), «persona» o «movimiento».
    distancia: cm desde la cámara, o None si no se ha podido estimar.
    caja: recuadro (x1, y1, x2, y2) en píxeles, si viene de una imagen real.
    ancho_cm, alto_cm: tamaño aproximado, o None si no se ha podido medir.
    """

    clase: str
    rumbo: float
    distancia: Optional[float]
    confianza: float = 1.0
    caja: Optional[tuple] = None
    en_movimiento: bool = False
    ancho_cm: Optional[float] = None
    alto_cm: Optional[float] = None


@dataclass
class Observacion:
    """Todo lo que percibe el robot en un instante."""

    instante: float
    marcas: list = field(default_factory=list)
    objetos: list = field(default_factory=list)

    def intrusos(self, clases):
        return [o for o in self.objetos if o.clase in clases or o.en_movimiento]

    def objetos_quietos(self, clases_intruso):
        return [o for o in self.objetos if o.clase not in clases_intruso and not o.en_movimiento]
