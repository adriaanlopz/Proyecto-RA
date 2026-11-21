"""Máquina de estados de la misión completa: mapear → rondas → volver a la base."""
from enum import Enum

import config
from mision.acciones import ir_a_nodo
from mision.exploracion import Exploracion
from mision.ronda import Ronda, procesar_decisiones
from nucleo.tipos import Pose
from robot import piloto


class Estado(Enum):
    MAPEAR = "mapear"
    RONDA = "ronda"
    VOLVER_A_BASE = "volver a la base"
    TERMINADA = "terminada"


class Mision:
    def __init__(self, ctx, rondas=1, mapear=True):
        self.ctx = ctx
        self.rondas = rondas
        self.mapear = mapear
        self.estado = Estado.MAPEAR if mapear else Estado.RONDA
        self.resumenes = []

    async def _empezar(self):
        ctx = self.ctx
        await ctx.robot.desacoplar()
        ctx.localizador.fijar(await ctx.robot.leer_pose(), Pose(0.0, 0.0, 0.0))
        ctx.nodo_actual = "BASE"
        await ctx.robot.sonido("ok")

    async def _volver_a_base(self):
        ctx = self.ctx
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

    async def ejecutar(self):
        ctx = self.ctx
        await self._empezar()
        try:
            if self.estado == Estado.MAPEAR:
                await Exploracion(ctx).ejecutar()
                await ctx.notificador.enviar_texto(
                    f"🗺️ <b>Mapa del museo terminado</b>\n{len(ctx.grafo.nodos)} nodos · "
                    f"{len(ctx.gemelo.obras)} obras vigiladas")
                self.estado = Estado.RONDA
            numero = ctx.gemelo.ronda
            for _ in range(self.rondas):
                numero += 1
                ronda = Ronda(ctx, numero)
                resultado = await ronda.ejecutar()
                self.resumenes.append(ronda.resumen)
                if resultado == "bateria":
                    break
        finally:
            self.estado = Estado.VOLVER_A_BASE
            await procesar_decisiones(ctx)
            await self._volver_a_base()
            self.estado = Estado.TERMINADA
            await ctx.actualizar_gemelo("en la base", forzar=True)
        return self.resumenes


def contexto_simulado(carpeta_datos, respuestas_automaticas=None, silencioso=False):
    """Contexto completo sobre el museo simulado (para probar sin el robot)."""
    from avisos.consola import NotificadorConsola
    from gemelo.gemelo import Gemelo
    from mapa.slam import SlamTopologico
    from mision.contexto import Contexto
    from simulador import escenario
    from simulador.percepcion_simulada import PercepcionSimulada
    from simulador.robot_simulado import RobotSimulado

    mundo = escenario.crear_mundo()
    robot = RobotSimulado(mundo)
    gemelo = Gemelo(nombre=escenario.MUSEO["nombre"], salas=escenario.MUSEO["salas"], paredes=escenario.MUSEO["paredes"])
    slam = SlamTopologico(gemelo.grafo, config.PESO_ODOMETRIA, config.PESO_CAMARA)
    notificador = NotificadorConsola(carpeta_datos, respuestas_automaticas, silencioso)
    ctx = Contexto(robot, PercepcionSimulada(mundo, robot), gemelo, slam, notificador, carpeta_datos,
                   al_empezar_ronda=escenario.al_empezar_ronda(mundo),
                   al_llegar_a_nodo=escenario.al_llegar_a_nodo(mundo), silencioso=silencioso)
    return ctx, mundo
