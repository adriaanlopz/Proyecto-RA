"""Pruebas del adaptador del Create 3 con un SDK simulado: comprueba que se llama al SDK como en la Lab 02."""
import asyncio
import math
import unittest
from types import SimpleNamespace

import config
from robot import create3
from robot.create3 import CALIBRACION_IR, ConexionPerdida, RobotCreate3, lectura_a_cm


class RelojFalso:
    """Reloj que solo avanza cuando el adaptador duerme: las pruebas de giros no esperan de verdad."""

    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t

    async def dormir(self, segundos):
        self.t += segundos


class SDKDePrueba:
    """Imita los métodos de irobot_edu_sdk.robots.Create3 que usa el adaptador y apunta las llamadas.

    Si tiene reloj, mueve la pose con las velocidades de las ruedas, como la odometría del robot.
    """

    def __init__(self):
        self.reloj = None
        self.velocidad = (0.0, 0.0)
        self._t = 0.0
        self.llamadas = []
        self.eventos = {}
        self.pose = SimpleNamespace(x=10.0, y=-5.0, heading=90.0)
        self.ir = [0] * 7
        self.respuestas_pose = None
        self.acoplado = 1
        self.resultado_dock = 1

    def when_bumped(self, condicion, funcion):
        self.eventos["choque"] = funcion

    def when_cliff_sensor(self, condicion, funcion):
        self.eventos["precipicio"] = funcion

    def _integrar(self):
        if self.reloj is None:
            return
        t = self.reloj()
        dt, self._t = t - self._t, t
        izquierda, derecha = self.velocidad
        v = (izquierda + derecha) / 2
        self.pose.heading += math.degrees((derecha - izquierda) / config.DISTANCIA_ENTRE_RUEDAS_CM) * dt
        self.pose.x += v * dt * math.cos(math.radians(self.pose.heading))
        self.pose.y += v * dt * math.sin(math.radians(self.pose.heading))

    async def get_position(self):
        if self.respuestas_pose is not None:
            return self.respuestas_pose.pop(0) if self.respuestas_pose else None
        self._integrar()
        return self.pose

    async def get_ir_proximity(self):
        return SimpleNamespace(sensors=self.ir)

    async def set_wheel_speeds(self, izquierda, derecha):
        self._integrar()
        self.velocidad = (izquierda, derecha)
        self.llamadas.append(("ruedas", round(izquierda, 2), round(derecha, 2)))

    async def turn_left(self, grados):
        self.llamadas.append(("izquierda", grados))

    async def turn_right(self, grados):
        self.llamadas.append(("derecha", grados))

    async def move(self, cm):
        self.llamadas.append(("mover", cm))

    async def wait(self, segundos):
        self.llamadas.append(("esperar", segundos))

    async def get_battery_level(self):
        return 15000, 77

    async def dock(self):
        self.llamadas.append(("dock",))
        return {"status": 0, "result": self.resultado_dock}

    async def undock(self):
        self.llamadas.append(("undock",))
        return {"status": 0, "result": 0}

    async def get_docking_values(self):
        return {"contacts": self.acoplado}

    async def set_lights_on_rgb(self, r, g, b):
        self.llamadas.append(("luz", r, g, b))

    async def set_lights_blink_rgb(self, r, g, b):
        self.llamadas.append(("parpadeo", r, g, b))

    async def play_note(self, nota, duracion):
        self.llamadas.append(("nota", nota))


def ejecutar(corrutina):
    return asyncio.run(corrutina)


class AdaptadorCreate3(unittest.TestCase):
    def setUp(self):
        self.sdk = SDKDePrueba()
        self.robot = RobotCreate3(self.sdk)

    def _con_reloj(self):
        reloj = RelojFalso()
        self.robot.reloj, self.robot.dormir, self.sdk.reloj = reloj, reloj.dormir, reloj
        return reloj

    def test_velocidades_a_ruedas_con_arranque_suave(self):
        reloj = self._con_reloj()
        ejecutar(self.robot.velocidades(20.0, 90.0))
        self.assertEqual(self.sdk.llamadas[-1], ("ruedas", 0.0, 0.0))
        reloj.t += 0.1
        ejecutar(self.robot.velocidades(20.0, 90.0))
        self.assertAlmostEqual(self.robot._v, config.ACELERACION_MAX_CM_S2 * 0.1)
        for _ in range(40):
            reloj.t += 0.1
            ejecutar(self.robot.velocidades(20.0, 90.0))
        b = config.DISTANCIA_ENTRE_RUEDAS_CM
        esperado = math.radians(90.0) * b / 2
        self.assertEqual(self.sdk.llamadas[-1], ("ruedas", round(20 - esperado, 2), round(20 + esperado, 2)))
        reloj.t += 0.1
        ejecutar(self.robot.velocidades(0.0, 0.0))
        self.assertAlmostEqual(self.robot._v, 20.0 - config.DECELERACION_MAX_CM_S2 * 0.1)
        ejecutar(self.robot.parar())
        self.assertEqual(self.sdk.llamadas[-1], ("ruedas", 0.0, 0.0))

    def test_giros_y_avance_con_la_odometria(self):
        self._con_reloj()
        ejecutar(self.robot.girar(45))
        self.assertAlmostEqual(self.sdk.pose.heading, 135.0, delta=2.5)
        ejecutar(self.robot.girar(-30))
        self.assertAlmostEqual(self.sdk.pose.heading, 105.0, delta=2.5)
        x, y = self.sdk.pose.x, self.sdk.pose.y
        ejecutar(self.robot.avanzar(-10))
        self.assertAlmostEqual(math.hypot(self.sdk.pose.x - x, self.sdk.pose.y - y), 10.0, delta=1.5)
        self.assertFalse([c for c in self.sdk.llamadas if c[0] in ("izquierda", "derecha", "mover")])
        self.assertEqual(self.sdk.llamadas[-1], ("ruedas", 0.0, 0.0))

    def test_pose(self):
        pose = ejecutar(self.robot.leer_pose())
        self.assertEqual((pose.x, pose.y, pose.theta), (10.0, -5.0, 90.0))

    def test_ir_en_el_orden_de_la_lab_02(self):
        self.sdk.ir = [100, 200, 300, 400, 500, 600, 700]
        distancias = ejecutar(self.robot.leer_ir())
        indice, a, b, umbral = CALIBRACION_IR[0]
        self.assertEqual(indice, 6)
        self.assertAlmostEqual(distancias[0], lectura_a_cm(700, a, b, umbral))
        self.sdk.ir = [0] * 7
        self.assertTrue(all(math.isinf(d) for d in ejecutar(self.robot.leer_ir())))

    def test_reintenta_y_avisa_si_se_pierde_el_bluetooth(self):
        self.sdk.respuestas_pose = [None, None, self.sdk.pose]
        self.assertEqual(ejecutar(self.robot.leer_pose()).x, 10.0)
        self.sdk.respuestas_pose = []
        anterior = create3.INTENTOS_BLUETOOTH
        create3.INTENTOS_BLUETOOTH = 2
        try:
            with self.assertRaises(ConexionPerdida):
                ejecutar(self.robot.leer_pose())
        finally:
            create3.INTENTOS_BLUETOOTH = anterior

    def test_base_de_carga(self):
        self.assertTrue(ejecutar(self.robot.acoplar()))
        self.sdk.resultado_dock = 0
        self.assertFalse(ejecutar(self.robot.acoplar()))
        ejecutar(self.robot.desacoplar())
        self.assertIn(("undock",), self.sdk.llamadas)
        self.sdk.llamadas.clear()
        self.sdk.acoplado = 0
        ejecutar(self.robot.desacoplar())
        self.assertNotIn(("undock",), self.sdk.llamadas)

    def test_eventos_de_choque_y_levantado(self):
        ejecutar(self.sdk.eventos["choque"](self.sdk))
        self.assertTrue(self.robot.choque)
        self.assertEqual(self.sdk.llamadas[-1], ("ruedas", 0, 0))
        ejecutar(self.sdk.eventos["precipicio"](self.sdk))
        self.assertTrue(self.robot.levantado)

    def test_bateria_luces_y_sonido(self):
        self.assertEqual(ejecutar(self.robot.bateria()), 77)
        ejecutar(self.robot.luz("alarma", parpadeo=True))
        self.assertEqual(self.sdk.llamadas[-1], ("parpadeo", 255, 0, 0))
        ejecutar(self.robot.sonido("alarma"))
        self.assertEqual(sum(1 for c in self.sdk.llamadas if c[0] == "nota"), 6)


if __name__ == "__main__":
    unittest.main()
