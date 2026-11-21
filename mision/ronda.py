"""Ronda de vigilancia: recorre todos los nodos, compara lo que ve con el gemelo y avisa de los cambios.

  - Objeto nuevo: lo mira, se asegura de que sigue ahí (confirmación) y envía la foto con su ubicación.
  - Obra desaparecida: al terminar la ronda, va al nodo más cercano, mira el hueco y envía la foto.
  - Intruso: interrumpe la ronda y aplica el protocolo de persecución; después sigue por donde iba.
  - Decisiones: «Es normal» enseña al gemelo (la obra nueva pasa a la referencia o la desaparecida se quita).
"""
import config
from avisos.plano import dibujar_plano
from nucleo.geometria import distancia
from persecucion.perseguir import perseguir
from robot import piloto
from mision.acciones import barrido, ir_a_nodo, observar_quieto
from vigilancia.anomalias import Acumulador, coincide, desaparecidas, es_nuevo
from vigilancia.localizacion import describir_ubicacion, posicion_objeto


async def procesar_decisiones(ctx):
    """Aplica las respuestas de las personas a las alertas pendientes."""
    gemelo = ctx.gemelo
    for id_anomalia, decision, quien in await ctx.notificador.leer_decisiones():
        anomalia = gemelo.anomalia(id_anomalia)
        if anomalia is None or anomalia.estado != "pendiente":
            continue
        anomalia.estado, anomalia.decidido_por = decision, quien
        if decision == "normal" and anomalia.tipo == "nuevo":
            obra = gemelo.nueva_obra(anomalia.clase, anomalia.x, anomalia.y)
            ctx.log(f"{id_anomalia} es normal ({quien}): {obra.nombre} pasa a formar parte del museo.")
        elif decision == "normal" and anomalia.tipo == "desaparecido":
            for obra in [o for o in gemelo.obras if coincide(o, anomalia.clase, anomalia.x, anomalia.y, 1.0)]:
                gemelo.quitar_obra(obra.id)
            ctx.log(f"{id_anomalia} es normal ({quien}): la obra deja de vigilarse.")
        else:
            ctx.log(f"{id_anomalia} atendida por {quien}.")


async def _confirmar(ctx, avistamiento, intentos=3):
    """Mira al objeto y cuenta cuántas veces lo vuelve a ver en el mismo sitio."""
    await piloto.mirar_a(ctx.robot, ctx.localizador, avistamiento.x, avistamiento.y)
    vistas = 0
    for _ in range(intentos):
        observacion = await observar_quieto(ctx)
        pose = await ctx.pose()
        for objeto in observacion.objetos_quietos(config.CLASES_INTRUSO):
            punto = posicion_objeto(pose, objeto, config.CAMARA_A_CENTRO_CM)
            if objeto.clase == avistamiento.clase and punto and \
                    distancia(*punto, avistamiento.x, avistamiento.y) <= config.RADIO_MISMO_OBJETO_CM:
                avistamiento.anadir(*punto)
                vistas += 1
                break
    return vistas


async def _alertar(ctx, tipo, clase, x, y, texto, excluir_obra=None):
    gemelo = ctx.gemelo
    ubicacion = describir_ubicacion(gemelo, x, y, excluir_obra)
    anomalia = gemelo.nueva_anomalia(tipo, clase, x, y, ubicacion, ctx.robot.ahora())
    mensaje = f"{texto}\n📍 {ubicacion}\n🕒 Ronda {gemelo.ronda} · {anomalia.id}"
    await ctx.robot.luz("alarma", parpadeo=True)
    await ctx.robot.sonido("alarma")
    ctx.log(f"{anomalia.id}: {texto} {ubicacion}")
    await ctx.actualizar_gemelo("alarma", forzar=True)
    titulo = {"nuevo": "objeto nuevo", "desaparecido": "obra desaparecida"}.get(tipo, tipo)
    plano = dibujar_plano(gemelo, marcar=(x, y), titulo=f"{anomalia.id}: {titulo} ({clase})")
    await ctx.notificador.enviar_alerta(anomalia, mensaje, await ctx.percepcion.foto(), plano)
    await ctx.robot.luz("ronda")
    return anomalia


class Ronda:
    def __init__(self, ctx, numero):
        self.ctx = ctx
        self.numero = numero
        self.vistos = Acumulador(config.RADIO_MISMO_OBJETO_CM)
        self.avisados = []
        self.visitados = []
        self.intruso_visto = False
        self.resumen = {"ronda": numero, "nodos": 0, "nuevos": 0, "desaparecidos": 0, "intrusos": 0, "bloqueos": 0}

    def _al_observar(self, pose, observacion):
        if observacion.intrusos(config.CLASES_INTRUSO):
            self.intruso_visto = True
            return True
        for objeto in observacion.objetos_quietos(config.CLASES_INTRUSO):
            punto = posicion_objeto(pose, objeto, config.CAMARA_A_CENTRO_CM)
            if punto:
                self.vistos.anadir(objeto.clase, *punto)
        return False

    def _ya_avisado(self, objeto):
        return any(a.clase == objeto.clase and distancia(a.x, a.y, objeto.x, objeto.y) <= config.RADIO_MISMO_OBJETO_CM
                   for a in self.avisados)

    async def _vigilar_nodo(self):
        """Barrido en el nodo: persecución si hay intruso; confirmación y aviso de objetos nuevos."""
        ctx = self.ctx
        self.intruso_visto = False
        await barrido(ctx, self._al_observar)
        if self.intruso_visto:
            self.resumen["intrusos"] += 1
            await perseguir(ctx)
            return
        for objeto in list(self.vistos.objetos):
            if self._ya_avisado(objeto) or not es_nuevo(objeto, ctx.gemelo.obras, config.RADIO_MISMO_OBJETO_CM):
                continue
            if await _confirmar(ctx, objeto) < 2:
                ctx.log(f"La {objeto.clase} no se confirma: no aviso.")
                self.avisados.append(objeto)
                continue
            self.avisados.append(objeto)
            self.resumen["nuevos"] += 1
            await _alertar(ctx, "nuevo", objeto.clase, objeto.x, objeto.y, f"🚨 Objeto nuevo: {objeto.clase}")

    def _revisada(self, obra):
        """Una obra solo cuenta como desaparecida si en esta ronda se ha visitado algún nodo cerca de ella."""
        alcance = 0.8 * config.ALCANCE_OBJETOS_CM
        return any(distancia(x, y, obra.x, obra.y) <= alcance for x, y in self.visitados)

    async def _revisar_desaparecidas(self):
        ctx = self.ctx
        candidatas = desaparecidas(ctx.gemelo.obras, self.vistos.objetos, config.RADIO_MISMO_OBJETO_CM)
        for obra in [o for o in candidatas if self._revisada(o)]:
            cercano = min(ctx.grafo.nodos.values(), key=lambda n: distancia(n.x, n.y, obra.x, obra.y))
            if await ir_a_nodo(ctx, cercano.nombre, relocalizar_al_llegar=False):
                await piloto.mirar_a(ctx.robot, ctx.localizador, obra.x, obra.y)
                await observar_quieto(ctx)
            self.resumen["desaparecidos"] += 1
            await _alertar(ctx, "desaparecido", obra.clase, obra.x, obra.y,
                           f"🚨 Falta la obra «{obra.nombre}»", excluir_obra=obra.id)

    async def ejecutar(self):
        """Hace la ronda. Devuelve «bateria» si hay que volver a cargar, «ok» si termina."""
        ctx = self.ctx
        ctx.gemelo.ronda = self.numero
        if ctx.al_empezar_ronda:
            ctx.al_empezar_ronda(self.numero)
        ctx.grafo.desbloquear_todas()
        await ctx.robot.luz("ronda")
        ctx.log(f"Empieza la ronda {self.numero}.")
        orden = [ctx.nodo_actual] + ctx.grafo.recorrido_ronda(ctx.nodo_actual)
        for destino in [n for n in orden if n != "BASE"]:
            await procesar_decisiones(ctx)
            if await ctx.robot.bateria() < config.BATERIA_MINIMA_PCT:
                ctx.log("Batería baja: interrumpo la ronda y vuelvo a la base.")
                return "bateria"
            if not await ir_a_nodo(ctx, destino):
                ctx.log(f"No he podido llegar a {destino}.")
                continue
            self.resumen["nodos"] += 1
            pose = await ctx.pose()
            self.visitados.append((pose.x, pose.y))
            if ctx.al_llegar_a_nodo:
                ctx.al_llegar_a_nodo(self.numero, destino, pose)
            await ctx.actualizar_gemelo("ronda")
            await self._vigilar_nodo()
        await self._revisar_desaparecidas()
        await procesar_decisiones(ctx)
        self.resumen["bloqueos"] = sum(a.bloqueada for a in ctx.grafo.aristas.values())
        r = self.resumen
        texto = (f"✅ Ronda {self.numero} terminada: {r['nodos']} nodos visitados, {r['nuevos']} objetos nuevos, "
                 f"{r['desaparecidos']} obras desaparecidas, {r['intrusos']} intrusos.")
        ctx.log(texto)
        await ctx.notificador.enviar_texto(texto)
        await ctx.actualizar_gemelo("ronda terminada", copia_de_ronda=True)
        return "ok"
