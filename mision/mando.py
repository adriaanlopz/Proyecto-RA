"""Mando a distancia por Telegram: atiende los comandos mientras la misión sigue su curso.

Corre como una tarea en paralelo a la misión. Las consultas (/estado, /foto, /plano, /alertas, /informe) se
responden al momento; las órdenes (/ronda, /base, /parar, /seguir) dejan una marca que la misión, el piloto y la
persecución respetan en cuanto pueden.
"""
import asyncio
from pathlib import Path

from avisos import mensajes
from avisos.plano import dibujar_plano
from avisos.telegram import COMANDOS, ORDENES

ICONOS = {"nuevo": "🚨", "desaparecido": "🖼️", "intruso": "🚷"}
NOMBRES = {"nuevo": "Objeto nuevo", "desaparecido": "Falta una obra", "intruso": "Intruso"}


class Mando:
    def __init__(self, ctx, mision, intervalo_s=1.5):
        self.ctx = ctx
        self.mision = mision
        self.intervalo = intervalo_s
        self.ronda_pedida = False

    async def escuchar(self):
        """Bucle de la tarea: lee comandos cada pocos segundos y los atiende."""
        notificador = self.ctx.notificador
        notificador.escucha_activa = True
        await notificador.configurar()
        while True:
            try:
                for comando in await notificador.leer_comandos():
                    await self.atender(comando)
            except asyncio.CancelledError:
                raise
            except Exception as error:
                print(f"[Mando] Error al atender un comando: {error!r}")
            await asyncio.sleep(self.intervalo)

    async def atender(self, comando):
        nombre, quien = comando["comando"], comando["quien"]
        if nombre in ORDENES and not self.ctx.notificador.puede_ordenar(comando.get("usuario", set())):
            await self.ctx.notificador.enviar_texto(f"⛔ {mensajes.e(quien)}, no tienes permiso para mover el robot.")
            return
        self.ctx.log(f"Comando /{nombre} de {quien}.", "tenue")
        await getattr(self, f"_{nombre}")(quien)

    def _pendientes(self):
        return [a for a in self.ctx.gemelo.anomalias if a.estado == "pendiente"]

    async def _estado(self, quien):
        ctx = self.ctx
        pose = await ctx.pose()
        estado = ctx.gemelo.robot.get("estado", "-")
        if ctx.robot.orden == "pausa":
            estado += " (en pausa)"
        lugar, coordenadas = mensajes.ubicacion(ctx.gemelo, pose.x, pose.y)
        texto = "\n".join([
            "📊 <b>Estado del vigilante</b>",
            f"🤖 {mensajes.e(estado.capitalize())}",
            f"📍 {mensajes.e(lugar)} · nodo {ctx.nodo_actual} ({coordenadas})",
            f"🔋 {await ctx.robot.bateria()} %",
            f"🔁 {'Ronda ' + str(ctx.gemelo.ronda) if ctx.gemelo.ronda else 'Mapeo'}",
            f"🚨 {mensajes.cuantos(len(self._pendientes()), 'alerta pendiente', 'alertas pendientes')}",
        ])
        await ctx.notificador.enviar_texto(texto)

    async def _foto(self, quien):
        ctx = self.ctx
        foto = await ctx.percepcion.foto(f"A petición de {quien} · Ronda {ctx.gemelo.ronda}")
        if not foto:
            await ctx.notificador.enviar_texto("📷 Todavía no tengo ninguna imagen.")
            return
        pose = await ctx.pose()
        lugar, _ = mensajes.ubicacion(ctx.gemelo, pose.x, pose.y)
        await ctx.notificador.enviar_imagen(foto, f"📷 Lo que veo ahora · {mensajes.e(lugar)}")

    async def _plano(self, quien):
        ctx = self.ctx
        pendientes = self._pendientes()
        plano = dibujar_plano(ctx.gemelo, titulo="Plano actual del museo",
                              subtitulo=f"Ronda {ctx.gemelo.ronda} · "
                                        f"{mensajes.cuantos(len(pendientes), 'alerta pendiente', 'alertas pendientes')}",
                              ronda_recorrido=ctx.gemelo.ronda, numerar_anomalias=pendientes)
        await ctx.notificador.enviar_imagen(plano, "🗺️ <b>Plano actual</b>: el robot en naranja y las alertas en rojo")

    async def _alertas(self, quien):
        pendientes = self._pendientes()
        if not pendientes:
            await self.ctx.notificador.enviar_texto("✅ No hay alertas pendientes: todo en su sitio.")
            return
        for a in pendientes[-5:]:
            texto = (f"{ICONOS.get(a.tipo, '⚠️')} <b>{a.id} · {NOMBRES.get(a.tipo, a.tipo)}: {mensajes.e(a.que or a.clase)}</b>\n"
                     f"📍 {mensajes.e(a.descripcion)}\n🕒 Ronda {a.ronda}")
            await self.ctx.notificador.enviar_alerta(a, texto)

    async def _informe(self, quien):
        carpeta = Path(self.ctx.carpeta_datos) / "informes"
        informes = sorted(carpeta.glob("ronda_*.html")) if carpeta.exists() else []
        if not informes:
            await self.ctx.notificador.enviar_texto("📄 Todavía no hay ninguna ronda terminada.")
            return
        ultimo = informes[-1]
        await self.ctx.notificador.enviar_documento(ultimo.name, ultimo.read_bytes(),
                                                    f"📄 Informe de la ronda {int(ultimo.stem.split('_')[1])}")

    async def _ronda(self, quien):
        if self.mision.en_ronda:
            texto = f"🔁 Ya estoy haciendo la ronda {self.ctx.gemelo.ronda}."
        elif self.mision.mapeando:
            texto = "🗺️ Estoy mapeando el museo: la ronda empezará al terminar."
        else:
            self.ronda_pedida = True
            texto = "▶️ Empiezo una ronda en cuanto pueda."
        await self.ctx.notificador.enviar_texto(texto)

    async def _base(self, quien):
        self.ctx.robot.orden = "base"
        await self.ctx.notificador.enviar_texto("🏠 Dejo lo que estoy haciendo y vuelvo a la base.")

    async def _parar(self, quien):
        self.ctx.robot.orden = "pausa"
        await self.ctx.robot.parar()
        self.ctx.log(f"{quien} ha parado el robot desde Telegram.", "aviso")
        await self.ctx.notificador.enviar_texto("⛔ <b>Me paro aquí.</b> /seguir para continuar o /base para volver.")

    async def _seguir(self, quien):
        if self.ctx.robot.orden == "pausa":
            self.ctx.robot.orden = None
            await self.ctx.notificador.enviar_texto("⏯️ Sigo con lo que estaba haciendo.")
        else:
            await self.ctx.notificador.enviar_texto("No estaba parado.")

    async def _ayuda(self, quien):
        lineas = ["🤖 <b>Vigilante del museo</b>: esto es lo que puedo hacer", ""]
        lineas += [f"/{nombre} · {descripcion}" for nombre, descripcion in COMANDOS.items()]
        lineas += ["", "También puedes usar los botones de abajo."]
        await self.ctx.notificador.enviar_menu("\n".join(lineas))
