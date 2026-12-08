"""Pruebas del bot de Telegram y del mando a distancia, sin conexión a Internet (Telegram simulado)."""
import asyncio
import tempfile
import unittest
from pathlib import Path

from avisos.notificador import Notificador
from avisos.telegram import NotificadorTelegram, interpretar_comando, interpretar_mensaje
from mapa.localizador import Localizador
from mision.mision import Mision, contexto_simulado
from nucleo.tipos import Pose
from robot import piloto
from simulador import escenario
from simulador.robot_simulado import RobotSimulado


class NotificadorDePrueba(Notificador):
    """Guarda todo lo que se envía y entrega los comandos que se le ponen en la cola."""

    def __init__(self):
        self.enviados = []
        self.cola = []

    async def enviar_texto(self, texto):
        self.enviados.append(("texto", texto))

    async def enviar_alerta(self, anomalia, texto, foto=None, plano=None):
        self.enviados.append(("alerta", anomalia.id))

    async def enviar_imagen(self, imagen, texto):
        self.enviados.append(("imagen", texto))

    async def enviar_documento(self, nombre, datos, texto):
        self.enviados.append(("documento", nombre))

    async def enviar_menu(self, texto):
        self.enviados.append(("menu", texto))

    async def leer_comandos(self):
        comandos, self.cola = self.cola, []
        return comandos


def comando(nombre, quien="Ana"):
    return {"comando": nombre, "quien": quien, "usuario": {"1", "@ana"}}


class Interpretacion(unittest.TestCase):
    def test_comandos_y_botones(self):
        self.assertEqual(interpretar_comando("/estado"), "estado")
        self.assertEqual(interpretar_comando("/foto@vigilante_museo_bot"), "foto")
        self.assertEqual(interpretar_comando("📊 Estado"), "estado")
        self.assertEqual(interpretar_comando("⛔ Parar"), "parar")
        self.assertEqual(interpretar_comando("/start"), "ayuda")
        self.assertIsNone(interpretar_comando("hola"))

    def test_solo_el_chat_configurado(self):
        actualizacion = {"update_id": 5, "message": {"chat": {"id": -100}, "text": "/base",
                                                     "from": {"id": 7, "first_name": "Luis", "username": "Luis"}}}
        self.assertIsNone(interpretar_mensaje(actualizacion, "-200"))
        leido = interpretar_mensaje(actualizacion, "-100")
        self.assertEqual(leido["comando"], "base")
        self.assertIn("@luis", leido["usuario"])


class TelegramSimulado(unittest.TestCase):
    def test_sondeo_reparte_botones_y_comandos(self):
        bot = NotificadorTelegram("token", "-100", autorizados=["@ana"])
        llamadas = []
        respuestas = {"getUpdates": [
            {"update_id": 1, "callback_query": {"id": "q1", "data": "normal|A2", "from": {"first_name": "Ana"}}},
            {"update_id": 2, "message": {"chat": {"id": -100}, "text": "/foto", "from": {"id": 1, "first_name": "Ana"}}},
            {"update_id": 3, "message": {"chat": {"id": -999}, "text": "/base", "from": {"id": 9}}},
        ]}
        bot._llamar = lambda metodo, datos=None, archivos=None: (llamadas.append(metodo), respuestas.get(metodo))[1]
        comandos = asyncio.run(bot.leer_comandos())
        self.assertEqual([c["comando"] for c in comandos], ["foto"])
        self.assertEqual(bot.decisiones, [("A2", "normal", "Ana")])
        self.assertIn("answerCallbackQuery", llamadas)
        self.assertEqual(bot.desplazamiento, 4)
        self.assertTrue(bot.puede_ordenar({"@ana"}))
        self.assertFalse(bot.puede_ordenar({"@luis"}))


class MandoADistancia(unittest.TestCase):
    def setUp(self):
        self.notificador = NotificadorDePrueba()
        self.ctx, _ = contexto_simulado(Path(tempfile.mkdtemp()), notificador=self.notificador, silencioso=True)
        self.mision = Mision(self.ctx, rondas=0)

    def atender(self, nombre):
        asyncio.run(self.mision.mando.atender(comando(nombre)))
        return self.notificador.enviados[-1]

    def test_consultas(self):
        self.assertIn("Estado del vigilante", self.atender("estado")[1])
        self.assertEqual(self.atender("foto")[0], "imagen")
        self.assertEqual(self.atender("plano")[0], "imagen")
        self.assertIn("No hay alertas", self.atender("alertas")[1])
        self.assertIn("ninguna ronda", self.atender("informe")[1])
        self.assertEqual(self.atender("ayuda")[0], "menu")

    def test_ordenes(self):
        self.atender("parar")
        self.assertEqual(self.ctx.robot.orden, "pausa")
        self.atender("seguir")
        self.assertIsNone(self.ctx.robot.orden)
        self.atender("base")
        self.assertEqual(self.ctx.robot.orden, "base")
        self.mision.estado = self.mision.estado.__class__.ESPERAR
        self.atender("ronda")
        self.assertTrue(self.mision.mando.ronda_pedida)


class Recordatorios(unittest.TestCase):
    def test_repite_una_vez_las_alertas_sin_respuesta(self):
        from mision.ronda import recordar_pendientes
        notificador = NotificadorDePrueba()
        ctx, _ = contexto_simulado(Path(tempfile.mkdtemp()), notificador=notificador, silencioso=True)
        antigua = ctx.gemelo.nueva_anomalia("desaparecido", "jarrón", 0, 150, "Sala 1", 0.0)
        ctx.gemelo.nueva_anomalia("nuevo", "mochila", 300, 0, "Sala 2", 190.0)
        ctx.robot.reloj = 200.0
        asyncio.run(recordar_pendientes(ctx))
        asyncio.run(recordar_pendientes(ctx))
        self.assertEqual([e for e in notificador.enviados if e[0] == "alerta"], [("alerta", antigua.id)])


class OrdenesEnElRobot(unittest.TestCase):
    def test_el_piloto_obedece_la_orden_de_volver(self):
        robot = RobotSimulado(escenario.crear_mundo())
        localizador = Localizador()
        localizador.fijar(Pose(0, 0, 0), Pose(0, 0, 0))
        robot.orden = "base"
        self.assertEqual(asyncio.run(piloto.ir_a(robot, localizador, 100, 0)), piloto.CANCELADO)

    def test_base_desde_telegram_en_mitad_de_la_ronda(self):
        notificador = NotificadorDePrueba()
        ctx, _ = contexto_simulado(Path(tempfile.mkdtemp()), notificador=notificador, silencioso=True,
                                   tiempo_real=True, velocidad=2000)
        mision = Mision(ctx, rondas=2)
        mision.mando.intervalo = 0.005

        async def escenario_de_prueba():
            tarea = asyncio.create_task(mision.ejecutar())
            while not mision.en_ronda:
                await asyncio.sleep(0.005)
            notificador.cola.append(comando("base"))
            return await tarea

        resumenes = asyncio.run(escenario_de_prueba())
        self.assertEqual(len(resumenes), 1)
        self.assertTrue(ctx.robot.acoplado)
        self.assertIsNone(ctx.robot.orden)


if __name__ == "__main__":
    unittest.main()
