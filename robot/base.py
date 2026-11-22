"""Interfaz común del robot: la cumplen el Create 3 real y el robot simulado.

Toda la misión se programa contra esta interfaz, así que el mismo código funciona con el robot y sin él.
"""
from abc import ABC, abstractmethod

ANGULOS_IR = (-75.0, -50.0, -25.0, 0.0, 25.0, 50.0, 75.0)
"""Ángulo (grados, positivo a la izquierda) de cada uno de los 7 sensores IR, de derecha a izquierda."""

COLORES = {
    "ronda": (0, 255, 255),
    "mapeo": (0, 0, 255),
    "aviso": (255, 255, 0),
    "alarma": (255, 0, 0),
    "persecucion": (255, 0, 255),
    "ok": (0, 255, 0),
    "base": (255, 255, 255),
}


class Robot(ABC):
    """Operaciones que la misión necesita del robot. Poses en el sistema de la odometría."""

    def __init__(self):
        self.choque = False
        self.levantado = False
        self.orden = None
        """Orden de una persona (por Telegram): None, «pausa» (parar y esperar) o «base» (volver a la base)."""

    @abstractmethod
    async def leer_pose(self):
        """Pose de la odometría (nucleo.tipos.Pose)."""

    @abstractmethod
    async def leer_ir(self):
        """Distancias (cm) de los 7 sensores IR en el orden de ANGULOS_IR; infinito si no ven nada."""

    @abstractmethod
    async def velocidades(self, v, w):
        """Velocidad lineal v (cm/s) y angular w (grados/s, positivo a la izquierda)."""

    async def parar(self):
        await self.velocidades(0.0, 0.0)

    @abstractmethod
    async def girar(self, grados):
        """Gira en el sitio (positivo a la izquierda) y espera a terminar."""

    @abstractmethod
    async def avanzar(self, cm):
        """Avanza (o retrocede si es negativo) en línea recta y espera a terminar."""

    @abstractmethod
    async def esperar(self, segundos):
        """Espera sin bloquear al resto de tareas."""

    @abstractmethod
    def ahora(self):
        """Tiempo actual en segundos (real o simulado)."""

    @abstractmethod
    async def bateria(self):
        """Porcentaje de batería."""

    @abstractmethod
    async def acoplar(self):
        """Se acopla a la Home Base. Devuelve True si lo consigue."""

    @abstractmethod
    async def desacoplar(self):
        """Sale de la Home Base."""

    @abstractmethod
    async def luz(self, estado, parpadeo=False):
        """Pone el anillo de luz en el color de un estado de COLORES."""

    @abstractmethod
    async def sonido(self, tipo):
        """Reproduce un sonido: «ok», «aviso» o «alarma»."""

    async def esperar_si_pausado(self):
        """Si hay una orden de pausa, para el robot y espera a que se quite."""
        if self.orden == "pausa":
            await self.parar()
            while self.orden == "pausa":
                await self.esperar(0.3)

    def limpiar_eventos(self):
        self.choque = False
        self.levantado = False
