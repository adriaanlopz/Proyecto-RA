"""Contexto de la misión: reúne el robot, la percepción, el mapa, el gemelo y los avisos."""
import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Optional

from mapa.localizador import Localizador
from nucleo.salida import escribir


@dataclass
class Contexto:
    robot: object
    percepcion: object
    gemelo: object
    slam: object
    notificador: object
    carpeta_datos: Path
    localizador: Localizador = field(default_factory=Localizador)
    al_empezar_ronda: Optional[Callable] = None
    al_llegar_a_nodo: Optional[Callable] = None
    intervalo_guardado_s: float = 1.0
    nodo_actual: str = "BASE"
    silencioso: bool = False
    _ultimo_guardado: float = -math.inf

    @property
    def grafo(self):
        return self.gemelo.grafo

    def log(self, texto):
        instante = self.robot.ahora()
        if not self.silencioso:
            escribir(f"[{instante:7.1f} s] {texto}")
        self.gemelo.registrar(texto, instante)

    async def pose(self):
        return self.localizador.a_mapa(await self.robot.leer_pose())

    async def actualizar_gemelo(self, estado=None, forzar=False, copia_de_ronda=False):
        """Pasa la pose del robot al gemelo y lo guarda en disco como mucho una vez por intervalo."""
        pose = await self.pose()
        self.gemelo.actualizar_robot(pose, estado)
        ahora = self.robot.ahora()
        if forzar or copia_de_ronda or ahora - self._ultimo_guardado >= self.intervalo_guardado_s:
            self.gemelo.guardar(self.carpeta_datos, copia_de_ronda)
            self._ultimo_guardado = ahora
