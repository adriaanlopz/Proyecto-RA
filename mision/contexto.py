"""Contexto de la misión: reúne el robot, la percepción, el mapa, el gemelo y los avisos."""
import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Optional

from mapa.localizador import Localizador
from nucleo.salida import registro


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
    intervalo_bateria_s: float = 15.0
    nodo_actual: str = "BASE"
    silencioso: bool = False
    _ultimo_guardado: float = -math.inf
    _ultima_bateria: float = -math.inf

    @property
    def grafo(self):
        return self.gemelo.grafo

    def log(self, texto, tipo="info"):
        """Registra un mensaje en la consola (con color según el tipo) y en los eventos del gemelo."""
        instante = self.robot.ahora()
        if not self.silencioso:
            registro(instante, texto, tipo)
        self.gemelo.registrar(texto, instante, tipo)

    async def pose(self):
        return self.localizador.a_mapa(await self.robot.leer_pose())

    async def actualizar_gemelo(self, estado=None, forzar=False, copia_de_ronda=False):
        """Pasa la pose y la batería al gemelo y lo guarda en disco como mucho una vez por intervalo."""
        pose = await self.pose()
        ahora = self.robot.ahora()
        bateria = None
        if ahora - self._ultima_bateria >= self.intervalo_bateria_s:
            bateria = await self.robot.bateria()
            self._ultima_bateria = ahora
        self.gemelo.actualizar_robot(pose, estado, bateria)
        if forzar or copia_de_ronda or ahora - self._ultimo_guardado >= self.intervalo_guardado_s:
            self.gemelo.guardar(self.carpeta_datos, copia_de_ronda)
            self._ultimo_guardado = ahora

    def guardar_adjuntos(self, anomalia, foto=None, plano=None):
        """Guarda la foto y el plano de una alerta en datos/avisos y los enlaza desde la anomalía."""
        carpeta = Path(self.carpeta_datos) / "avisos"
        carpeta.mkdir(parents=True, exist_ok=True)
        if foto:
            (carpeta / f"{anomalia.id}_foto.jpg").write_bytes(foto)
            anomalia.foto = f"avisos/{anomalia.id}_foto.jpg"
        if plano:
            (carpeta / f"{anomalia.id}_plano.png").write_bytes(plano)
            anomalia.plano = f"avisos/{anomalia.id}_plano.png"
