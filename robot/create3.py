"""Adaptador del iRobot Create 3 real (SDK irobot_edu_sdk por Bluetooth) a la interfaz robot.base.Robot.

Usa las mismas llamadas que la Lab 02 (set_wheel_speeds, get_position, get_ir_proximity...) y su
calibración de los sensores IR.

Los giros y los avances no usan turn_left ni move del SDK, que van a la velocidad interna del robot: se hacen con
las ruedas y la odometría, despacio y con arranques y frenadas suaves, para que el portátil de encima no resbale ni
tiemble la pantalla. Solo es inmediata la parada (parar): choques, final de cada movimiento y órdenes.
"""
import asyncio
import math
import time

import config
from nucleo.geometria import normalizar_angulo
from nucleo.tipos import Pose
from robot.base import COLORES, Robot

CALIBRACION_IR = [
    (6, 122.2863, -0.43260, 25),
    (5, 101.8518, -0.43939, 18),
    (4, 127.3257, -0.44309, 27),
    (3, 228.9, -0.5129, 41),
    (2, 189.5197, -0.52484, 34),
    (1, 139.6740, -0.45674, 30),
    (0, 99.8048, -0.42450, 17),
]
"""Por sensor, de derecha a izquierda: índice en el vector del SDK y calibración distancia = a * lectura ** b
(Sesión 04 y Lab 02), con la lectura mínima por debajo de la cual se considera que no hay obstáculo.
El sensor central se recalibró el 23/11/2026 con el portátil encima (P02: 10,5, 20 y 30 cm con regla)."""


INTENTOS_BLUETOOTH = 5
"""Cada petición sin respuesta tarda 3 s (DEFAULT_TIMEOUT del SDK): 5 intentos son unos 15 s sin conexión."""


class ConexionPerdida(RuntimeError):
    """El robot no responde por Bluetooth después de varios intentos."""


def lectura_a_cm(lectura, a, b, umbral):
    if lectura < umbral:
        return math.inf
    return max(2.0, a * lectura ** b)


def conectar():
    """Crea el objeto del SDK conectado por Bluetooth a nuestro robot."""
    from irobot_edu_sdk.backend.bluetooth import Bluetooth
    from irobot_edu_sdk.robots import Create3
    return Create3(Bluetooth(config.NOMBRE_ROBOT))


class RobotCreate3(Robot):
    """Create 3 real. Recibe el objeto del SDK ya creado (ver conectar())."""

    def __init__(self, sdk):
        super().__init__()
        self.sdk = sdk
        self.reloj = time.monotonic
        self.dormir = asyncio.sleep
        self._v = self._w = 0.0
        self._ultimo_mando = None
        sdk.when_bumped([True, True], self._al_chocar)
        sdk.when_cliff_sensor([True], self._al_levantar)

    async def _al_chocar(self, _robot):
        self.choque = True
        self._v = self._w = 0.0
        await self.sdk.set_wheel_speeds(0, 0)

    async def _al_levantar(self, _robot):
        self.levantado = True

    async def _pedir(self, peticion, que):
        """Repite una petición al robot hasta que responde; si no responde nunca, lanza ConexionPerdida."""
        for intento in range(INTENTOS_BLUETOOTH):
            respuesta = await peticion()
            if respuesta is not None:
                return respuesta
            await asyncio.sleep(0.05 * (intento + 1))
        raise ConexionPerdida(f"El robot no responde por Bluetooth ({que}).")

    async def leer_pose(self):
        pose = await self._pedir(self.sdk.get_position, "posición")
        return Pose(pose.x, pose.y, pose.heading)

    async def leer_ir(self):
        ir = await self._pedir(self.sdk.get_ir_proximity, "sensores IR")
        lecturas = ir.sensors
        return [lectura_a_cm(lecturas[i], a, b, u) for i, a, b, u in CALIBRACION_IR]

    async def leer_ir_crudo(self):
        """Lecturas del SDK sin convertir, de derecha a izquierda (para recalibrar los IR)."""
        ir = await self._pedir(self.sdk.get_ir_proximity, "sensores IR")
        return [ir.sensors[i] for i, *_ in CALIBRACION_IR]

    @staticmethod
    def _rampa(objetivo, actual, subir, bajar):
        """Acercarse a la velocidad objetivo cambiando como mucho `subir` al acelerar y `bajar` al frenar."""
        limite = bajar if objetivo * actual >= 0 and abs(objetivo) <= abs(actual) else subir
        return actual + max(-limite, min(limite, objetivo - actual))

    async def parar(self):
        """Parada inmediata, sin rampa."""
        self._v = self._w = 0.0
        self._ultimo_mando = self.reloj()
        await self.sdk.set_wheel_speeds(0, 0)

    async def velocidades(self, v, w):
        """v en cm/s y w en grados/s (positivo a la izquierda), con la aceleración limitada."""
        ahora = self.reloj()
        dt = 0.0 if self._ultimo_mando is None else min(0.5, max(0.0, ahora - self._ultimo_mando))
        self._ultimo_mando = ahora
        self._v = self._rampa(v, self._v, config.ACELERACION_MAX_CM_S2 * dt, config.DECELERACION_MAX_CM_S2 * dt)
        self._w = self._rampa(w, self._w, config.ACELERACION_GIRO_MAX_GRADOS_S2 * dt,
                              config.DECELERACION_GIRO_MAX_GRADOS_S2 * dt)
        w_rad = math.radians(self._w)
        b = config.DISTANCIA_ENTRE_RUEDAS_CM
        await self.sdk.set_wheel_speeds(self._v - w_rad * b / 2, self._v + w_rad * b / 2)

    async def girar(self, grados):
        """Gira en el sitio (positivo a la izquierda) midiendo con la odometría y frenando al acercarse."""
        if abs(grados) < 0.5:
            return
        hecho = await self._girar_tramo(grados, config.VELOCIDAD_GIRO_SUAVE_GRADOS_S)
        error = grados - hecho
        if abs(error) > 2.0:
            await self._girar_tramo(error, 10.0)

    async def _girar_tramo(self, grados, velocidad_max):
        """Gira y devuelve lo girado de verdad, contando lo que se pasa al frenar.

        Por Bluetooth, la pose llega con retraso: se frena antes, lo que se giraría durante una vuelta del bucle.
        """
        sentido = 1.0 if grados > 0 else -1.0
        anterior = (await self.leer_pose()).theta
        girado, ultimo = 0.0, self.reloj()
        limite = ultimo + 4.0 + 2.0 * abs(grados) / velocidad_max
        while self.reloj() < limite:
            theta = (await self.leer_pose()).theta
            ahora = self.reloj()
            ciclo, ultimo = ahora - ultimo, ahora
            girado += sentido * normalizar_angulo(theta - anterior)
            anterior = theta
            falta = abs(grados) - girado
            if falta <= config.TOLERANCIA_GIRO_GRADOS + abs(self._w) * ciclo:
                break
            await self.velocidades(0.0, sentido * max(5.0, min(velocidad_max, 1.5 * falta)))
            await self.dormir(0.02)
        await self.parar()
        await self.dormir(0.3)
        theta = (await self.leer_pose()).theta
        return sentido * girado + normalizar_angulo(theta - anterior)

    async def avanzar(self, cm):
        """Avanza en línea recta (o retrocede si cm < 0) midiendo con la odometría y frenando al llegar."""
        if abs(cm) < 0.5:
            return
        sentido = 1.0 if cm > 0 else -1.0
        inicio = await self.leer_pose()
        ultimo = self.reloj()
        limite = ultimo + 4.0 + 2.0 * abs(cm) / config.VELOCIDAD_RONDA_CM_S
        while self.reloj() < limite:
            pose = await self.leer_pose()
            ahora = self.reloj()
            ciclo, ultimo = ahora - ultimo, ahora
            falta = abs(cm) - math.hypot(pose.x - inicio.x, pose.y - inicio.y)
            if falta <= 1.0 + abs(self._v) * ciclo or (self.choque and sentido > 0):
                break
            await self.velocidades(sentido * max(3.0, min(config.VELOCIDAD_RONDA_CM_S, 1.2 * falta)), 0.0)
            await self.dormir(0.02)
        await self.parar()

    async def esperar(self, segundos):
        await self.sdk.wait(segundos)

    def ahora(self):
        return asyncio.get_running_loop().time()

    async def bateria(self):
        _, porcentaje = await self.sdk.get_battery_level()
        return porcentaje

    async def acoplar(self):
        """dock() devuelve {'status': DockStatus, 'result': DockResult}; DockResult.DOCKED vale 1."""
        respuesta = await self.sdk.dock()
        return bool(respuesta) and int(respuesta.get("result", 0)) == 1

    async def acoplado(self):
        valores = await self.sdk.get_docking_values()
        return bool(valores) and valores.get("contacts", 0) != 0

    async def desacoplar(self):
        """Solo pide salir de la base si está acoplado: si no, el SDK esperaría 30 s una respuesta.

        Con tiempo límite: alguna vez la orden del SDK no termina nunca y deja el programa colgado.
        """
        if await self.acoplado():
            try:
                await asyncio.wait_for(self.sdk.undock(), 45.0)
            except asyncio.TimeoutError:
                print("[Robot] La salida de la base no ha respondido en 45 s: sigo.")

    async def luz(self, estado, parpadeo=False):
        r, g, b = COLORES.get(estado, COLORES["ronda"])
        if parpadeo:
            await self.sdk.set_lights_blink_rgb(r, g, b)
        else:
            await self.sdk.set_lights_on_rgb(r, g, b)

    async def sonido(self, tipo):
        from irobot_edu_sdk.music import Note
        if tipo == "alarma":
            for _ in range(3):
                await self.sdk.play_note(Note.A5, 0.25)
                await self.sdk.play_note(Note.E5, 0.25)
        elif tipo == "aviso":
            await self.sdk.play_note(Note.E5, 0.3)
        else:
            await self.sdk.play_note(Note.C5, 0.2)
            await self.sdk.play_note(Note.G5, 0.2)
