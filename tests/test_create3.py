"""Pruebas del adaptador del Create 3 con un SDK simulado: comprueba que se llama al SDK como en la Lab 02."""
import asyncio
import math
import unittest
from types import SimpleNamespace

import config
from robot import create3
from robot.create3 import CALIBRACION_IR, ConexionPerdida, RobotCreate3, lectura_a_cm


class SDKDePrueba:
    """Imita los métodos de irobot_edu_sdk.robots.Create3 que usa el adaptador y apunta las llamadas."""

    def __init__(self):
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

    async def get_position(self):
        if self.respuestas_pose is not None:
            return self.respuestas_pose.pop(0) if self.respuestas_pose else None
        return self.pose

    async def get_ir_proximity(self):
        return SimpleNamespace(sensors=self.ir)

    async def set_wheel_speeds(self, izquierda, derecha):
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

    def test_velocidades_a_ruedas(self):
        ejecutar(self.robot.velocidades(20.0, 90.0))
        b = config.DISTANCIA_ENTRE_RUEDAS_CM
        esperado = math.radians(90.0) * b / 2
        self.assertEqual(self.sdk.llamadas[-1], ("ruedas", round(20 - esperado, 2), round(20 + esperado, 2)))

    def test_giros_y_avance(self):
        ejecutar(self.robot.girar(45))
        ejecutar(self.robot.girar(-30))
        ejecutar(self.robot.avanzar(-10))
        self.assertEqual(self.sdk.llamadas, [("izquierda", 45), ("derecha", 30), ("mover", -10)])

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
