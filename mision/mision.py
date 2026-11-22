"""Máquina de estados de la misión completa: mapear → rondas → volver a la base (→ esperar órdenes).

Mientras tanto, el mando de Telegram atiende los comandos en paralelo. En modo servicio, al terminar las rondas
previstas el robot se queda en la base esperando a que alguien pida otra ronda con /ronda.
"""
import asyncio
from enum import Enum

import config
from mision.acciones import ir_a_nodo
from mision.exploracion import Exploracion
from mision.mando import Mando
from mision.ronda import Ronda, procesar_decisiones
from nucleo.tipos import Pose
from robot import piloto


class Estado(Enum):
    MAPEAR = "mapear"
    RONDA = "ronda"
    VOLVER_A_BASE = "volver a la base"
    ESPERAR = "esperar órdenes"
    TERMINADA = "terminada"


class Mision:
    def __init__(self, ctx, rondas=1, mapear=True, servicio=False):
        self.ctx = ctx
        self.rondas = rondas
        self.mapear = mapear
        self.servicio = servicio
        self.estado = Estado.MAPEAR if mapear else Estado.RONDA
        self.resumenes = []
        self.mando = Mando(ctx, self)

    @property
    def en_ronda(self):
        return self.estado == Estado.RONDA

    @property
    def mapeando(self):
        return self.estado == Estado.MAPEAR

    async def _empezar(self):
        ctx = self.ctx
        await ctx.robot.desacoplar()
        ctx.localizador.fijar(await ctx.robot.leer_pose(), Pose(0.0, 0.0, 0.0))
        ctx.nodo_actual = "BASE"
        await ctx.robot.sonido("ok")

    async def _volver_a_base(self):
        ctx = self.ctx
        self.estado = Estado.VOLVER_A_BASE
        ctx.robot.orden = None if ctx.robot.orden == "base" else ctx.robot.orden
        ctx.log("Vuelvo a la base.", "mapa")
        if "BASE" not in ctx.grafo.nodos:
            return
        llegado = await ir_a_nodo(ctx, "BASE")
        if not llegado:
            ctx.grafo.desbloquear_todas()
            llegado = await ir_a_nodo(ctx, "BASE")
        if llegado:
            await piloto.orientar(ctx.robot, ctx.localizador, 180.0)
            acoplado = await ctx.robot.acoplar()
            ctx.log("Acoplado a la base." if acoplado else "No he podido acoplarme: me quedo delante de la base.",
                    "ok" if acoplado else "aviso")
        await ctx.robot.luz("base")
        await ctx.actualizar_gemelo("en la base", forzar=True)

    async def _ronda(self):
        """Una ronda completa. Devuelve el resultado de la ronda («ok», «bateria» o «base»)."""
        self.estado = Estado.RONDA
        ronda = Ronda(self.ctx, self.ctx.gemelo.ronda + 1)
        resultado = await ronda.ejecutar()
        self.resumenes.append(ronda.resumen)
        return resultado

    async def _esperar_ordenes(self):
        """Modo servicio: en la base, esperando a que alguien pida una ronda por Telegram."""
        ctx = self.ctx
        self.estado = Estado.ESPERAR
        await ctx.notificador.enviar_texto("🏠 En la base. Escribe /ronda para empezar otra ronda.")
        while True:
            await ctx.robot.esperar(1.0)
            if self.mando.ronda_pedida:
                self.mando.ronda_pedida = False
                ctx.robot.orden = None
                await ctx.robot.desacoplar()
                await self._ronda()
                await procesar_decisiones(ctx)
                await self._volver_a_base()
                self.estado = Estado.ESPERAR

    async def ejecutar(self):
        ctx = self.ctx
        await self._empezar()
        escucha = asyncio.create_task(self.mando.escuchar())
        try:
            if self.estado == Estado.MAPEAR:
                await Exploracion(ctx).ejecutar()
                await ctx.notificador.enviar_texto(
                    f"🗺️ <b>Mapa del museo terminado</b>\n{len(ctx.grafo.nodos)} nodos · "
                    f"{len(ctx.gemelo.obras)} obras vigiladas")
            for _ in range(self.rondas):
                if await self._ronda() in ("bateria", "base"):
                    break
            await procesar_decisiones(ctx)
            await self._volver_a_base()
            if self.servicio:
                await self._esperar_ordenes()
        finally:
            escucha.cancel()
            if self.estado not in (Estado.VOLVER_A_BASE, Estado.ESPERAR):
                await self._volver_a_base()
            self.estado = Estado.TERMINADA
            await ctx.actualizar_gemelo("en la base", forzar=True)
        return self.resumenes


def contexto_simulado(carpeta_datos, respuestas_automaticas=None, silencioso=False, notificador=None,
                      tiempo_real=False, velocidad=1.0):
    """Contexto completo sobre el museo simulado (para probar sin el robot).

    Con tiempo_real, el simulador va a la velocidad del reloj (multiplicada por velocidad) para poder usar el bot
    de Telegram mientras tanto.
    """
    from avisos.consola import NotificadorConsola
    from gemelo.gemelo import Gemelo
    from mapa.slam import SlamTopologico
    from mision.contexto import Contexto
    from simulador import escenario
    from simulador.percepcion_simulada import PercepcionSimulada
    from simulador.robot_simulado import RobotSimulado

    mundo = escenario.crear_mundo()
    robot = RobotSimulado(mundo, tiempo_real=tiempo_real, velocidad=velocidad)
    gemelo = Gemelo(nombre=escenario.MUSEO["nombre"], salas=escenario.MUSEO["salas"], paredes=escenario.MUSEO["paredes"])
    slam = SlamTopologico(gemelo.grafo, config.PESO_ODOMETRIA, config.PESO_CAMARA)
    notificador = notificador or NotificadorConsola(carpeta_datos, respuestas_automaticas, silencioso)
    ctx = Contexto(robot, PercepcionSimulada(mundo, robot), gemelo, slam, notificador, carpeta_datos,
                   al_empezar_ronda=escenario.al_empezar_ronda(mundo),
                   al_llegar_a_nodo=escenario.al_llegar_a_nodo(mundo), silencioso=silencioso)
    return ctx, mundo
