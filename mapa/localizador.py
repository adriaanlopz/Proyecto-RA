"""Localización: pasa la odometría del robot al sistema del mapa y la corrige con las marcas.

La odometría acumula error. Cada vez que el robot reconoce una marca conocida, se calcula su pose real y se
ajusta la transformación odometría → mapa, igual que la relocalización de la Lab 02 pero con la cámara.
"""
import math

from nucleo.geometria import normalizar_angulo
from nucleo.tipos import Pose


class Localizador:
    """Transformación rígida entre el sistema de la odometría y el del mapa."""

    def __init__(self):
        self.ref_odo = Pose(0.0, 0.0, 0.0)
        self.ref_mapa = Pose(0.0, 0.0, 0.0)
        self.correcciones = []

    def fijar(self, odo, mapa):
        """Declara que la pose de odometría odo corresponde a la pose del mapa mapa."""
        self.ref_odo = Pose(*odo.como_tupla())
        self.ref_mapa = Pose(*mapa.como_tupla())

    def a_mapa(self, odo):
        giro = math.radians(self.ref_mapa.theta - self.ref_odo.theta)
        dx, dy = odo.x - self.ref_odo.x, odo.y - self.ref_odo.y
        return Pose(self.ref_mapa.x + dx * math.cos(giro) - dy * math.sin(giro),
                    self.ref_mapa.y + dx * math.sin(giro) + dy * math.cos(giro),
                    normalizar_angulo(self.ref_mapa.theta + odo.theta - self.ref_odo.theta))

    def corregir(self, odo, pose_real, max_salto_cm=80.0, max_giro=25.0):
        """Ajusta la transformación para que odo corresponda a pose_real.

        Si la corrección es demasiado grande no es creíble (marca mal leída) y no se aplica.
        Devuelve el error corregido (cm, grados) o None si se ha descartado.
        """
        estimada = self.a_mapa(odo)
        salto = math.hypot(pose_real.x - estimada.x, pose_real.y - estimada.y)
        giro = abs(normalizar_angulo(pose_real.theta - estimada.theta))
        if salto > max_salto_cm or giro > max_giro:
            return None
        self.fijar(odo, pose_real)
        self.correcciones.append((salto, giro))
        return salto, giro
