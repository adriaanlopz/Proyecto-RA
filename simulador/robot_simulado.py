"""Create 3 simulado: cinemática diferencial, odometría con deriva, IR por trazado de rayos, choques y batería.

El tiempo es simulado: esperar() avanza el reloj sin dormir, así que una misión completa tarda segundos. Con
tiempo_real, además duerme lo que avanza el reloj (dividido por la velocidad), para poder usar el bot de Telegram
mientras el robot simulado hace la ronda.
"""
import asyncio
import math
import random

import config
from nucleo.geometria import normalizar_angulo
from nucleo.tipos import Pose
from robot.base import ANGULOS_IR, Robot

ALCANCE_IR_CM = 40.0
PASO_S = 0.05


class RobotSimulado(Robot):
    def __init__(self, mundo, pose_inicial=(0.0, 0.0, 0.0), deriva_distancia=0.015, deriva_giro=0.006,
                 descarga_pct_s=0.02, semilla=1, tiempo_real=False, velocidad=1.0):
        super().__init__()
        self.tiempo_real = tiempo_real
        self.velocidad = max(0.1, velocidad)
        self.mundo = mundo
        self.real = Pose(*pose_inicial)
        self.odo = Pose(*pose_inicial)
        self.deriva_distancia = deriva_distancia
        self.deriva_giro = deriva_giro
        self.descarga = descarga_pct_s
        self.reloj = 0.0
        self.v = 0.0
        self.w = 0.0
        self.carga = 100.0
        self.acoplado = False
        self.ultima_luz = None
        self.sonidos = []
        self.recorrido = 0.0
        self.azar = random.Random(semilla)

    def _integrar(self, dt):
        pasos = max(1, int(round(dt / PASO_S)))
        h = dt / pasos
        for _ in range(pasos):
            t = math.radians(self.real.theta)
            nx = self.real.x + self.v * math.cos(t) * h
            ny = self.real.y + self.v * math.sin(t) * h
            if self.v != 0 and self.mundo.colisiona(nx, ny, config.RADIO_ROBOT_CM):
                self.choque = True
                self.v = 0.0
            else:
                avance = math.hypot(nx - self.real.x, ny - self.real.y)
                self.real.x, self.real.y = nx, ny
                self.recorrido += avance
                to = math.radians(self.odo.theta)
                avance_odo = math.copysign(avance, self.v) * (1.0 + self.deriva_distancia)
                self.odo.x += avance_odo * math.cos(to)
                self.odo.y += avance_odo * math.sin(to)
            giro = self.w * h
            self.real.theta = normalizar_angulo(self.real.theta + giro)
            self.odo.theta = normalizar_angulo(self.odo.theta + giro * (1.0 + self.deriva_giro))
            self.mundo.avanzar(h)
            self.reloj += h
            self.carga = max(0.0, self.carga - self.descarga * h)

    async def leer_pose(self):
        return Pose(*self.odo.como_tupla())

    async def leer_ir(self):
        distancias = []
        for angulo in ANGULOS_IR:
            a = self.real.theta + angulo
            ox = self.real.x + config.RADIO_ROBOT_CM * math.cos(math.radians(a))
            oy = self.real.y + config.RADIO_ROBOT_CM * math.sin(math.radians(a))
            d = self.mundo.rayo(ox, oy, a, ALCANCE_IR_CM)
            distancias.append(math.inf if d >= ALCANCE_IR_CM else d)
        return distancias

    async def velocidades(self, v, w):
        self.v = max(-30.6, min(30.6, v))
        self.w = w
        self.acoplado = False

    async def girar(self, grados):
        velocidad = 90.0
        await self.velocidades(0.0, math.copysign(velocidad, grados))
        await self.esperar(abs(grados) / velocidad)
        await self.velocidades(0.0, 0.0)

    async def avanzar(self, cm):
        velocidad = 15.0
        await self.velocidades(math.copysign(velocidad, cm), 0.0)
        await self.esperar(abs(cm) / velocidad)
        await self.velocidades(0.0, 0.0)

    async def esperar(self, segundos):
        self._integrar(segundos)
        if self.tiempo_real:
            await asyncio.sleep(segundos / self.velocidad)

    def ahora(self):
        return self.reloj

    async def bateria(self):
        return int(self.carga)

    async def acoplar(self):
        bx, by = self.mundo.base
        self.acoplado = math.hypot(self.real.x - bx, self.real.y - by) < 40.0
        return self.acoplado

    async def desacoplar(self):
        self.acoplado = False

    async def luz(self, estado, parpadeo=False):
        self.ultima_luz = (estado, parpadeo)

    async def sonido(self, tipo):
        self.sonidos.append(tipo)
