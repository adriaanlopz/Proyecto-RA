"""Ronda de vigilancia: recorre todos los nodos, compara lo que ve con el gemelo y avisa de los cambios.

  - Objeto nuevo: lo mira, se asegura de que sigue ahí (confirmación) y envía la foto con su ubicación.
  - Obra desaparecida: al terminar la ronda, va al nodo más cercano, mira el hueco y envía la foto.
  - Intruso: interrumpe la ronda y aplica el protocolo de persecución; después sigue por donde iba.
  - Decisiones: «Es normal» enseña al gemelo (la obra nueva pasa a la referencia o la desaparecida se quita).
  - Al terminar: resumen, plano con el recorrido e informe HTML de la ronda.
"""
import time

import config
from avisos import mensajes
from avisos.informe import generar_informe
from avisos.plano import dibujar_plano
from mision.acciones import barrido, ir_a_nodo, observar_quieto
from nucleo.geometria import distancia
from persecucion.perseguir import perseguir
from robot import piloto
from vigilancia.anomalias import Acumulador, coincide, desaparecidas, es_nuevo
from vigilancia.zona import intrusos_en_zona, objetos_vigilados


async def procesar_decisiones(ctx):
    """Aplica las respuestas de las personas a las alertas pendientes."""
    gemelo = ctx.gemelo
    for id_anomalia, decision, quien in await ctx.notificador.leer_decisiones():
        anomalia = gemelo.anomalia(id_anomalia)
        if anomalia is None or anomalia.estado != "pendiente":
            continue
        anomalia.estado, anomalia.decidido_por = decision, quien
        if decision == "normal" and anomalia.tipo == "nuevo":
            obra = gemelo.nueva_obra(anomalia.clase, anomalia.x, anomalia.y, ancho=anomalia.ancho, alto=anomalia.alto)
            ctx.log(f"{id_anomalia} es normal ({quien}): «{obra.nombre}» pasa a formar parte del museo.", "ok")
        elif decision == "normal" and anomalia.tipo == "desaparecido":
            for obra in [o for o in gemelo.obras if coincide(o, anomalia.x, anomalia.y, 1.0)]:
                gemelo.quitar_obra(obra.id)
            ctx.log(f"{id_anomalia} es normal ({quien}): la obra deja de vigilarse.", "ok")
        else:
            ctx.log(f"{id_anomalia} atendida por {quien}.", "ok")
    await recordar_pendientes(ctx)


async def recordar_pendientes(ctx):
    """Si una alerta lleva más de RECORDATORIO_ALERTA_S sin respuesta, la repite una vez, con sirena."""
    ahora = ctx.robot.ahora()
    for anomalia in ctx.gemelo.anomalias:
        if anomalia.estado != "pendiente" or anomalia.recordatorios or \
                ahora - anomalia.instante < config.RECORDATORIO_ALERTA_S:
            continue
        anomalia.recordatorios += 1
        minutos = int((ahora - anomalia.instante) // 60)
        tipo = mensajes.TITULOS.get(anomalia.tipo, ("", anomalia.tipo))[1].capitalize()
        texto = (f"🔴 <b>Sigue sin atender · {anomalia.id}</b> (hace {minutos} min)\n"
                 f"{tipo}: {mensajes.e(anomalia.que or anomalia.clase)}\n📍 {mensajes.e(anomalia.descripcion)}")
        ctx.log(f"Recordatorio: {anomalia.id} sigue sin atender.", "aviso")
        await ctx.robot.sonido("aviso")
        await ctx.notificador.enviar_alerta(anomalia, texto)


async def _confirmar(ctx, avistamiento, intentos=3):
    """Mira al objeto y cuenta cuántas veces lo vuelve a ver en el mismo sitio."""
    await piloto.mirar_a(ctx.robot, ctx.localizador, avistamiento.x, avistamiento.y)
    vistas = 0
    for _ in range(intentos):
        observacion = await observar_quieto(ctx)
        pose = await ctx.pose()
        for objeto, punto in objetos_vigilados(ctx.gemelo, pose, observacion):
            if distancia(*punto, avistamiento.x, avistamiento.y) <= config.RADIO_MISMO_OBJETO_CM:
                avistamiento.anadir(*punto, ancho=objeto.ancho_cm, alto=objeto.alto_cm)
                vistas += 1
                break
    return vistas


async def alertar(ctx, tipo, clase, x, y, que, excluir_obra=None, extra=None, ancho=None, alto=None):
    """Crea la anomalía, hace la foto y el plano, los guarda y los envía con los botones de decisión."""
    gemelo = ctx.gemelo
    lugar, coordenadas = mensajes.ubicacion(gemelo, x, y, excluir_obra)
    anomalia = gemelo.nueva_anomalia(tipo, clase, x, y, f"{lugar} ({coordenadas})", ctx.robot.ahora(),
                                     ancho=ancho, alto=alto, que=que)
    texto = mensajes.alerta(anomalia, que, lugar, coordenadas, extra)
    titulo = mensajes.TITULOS.get(tipo, ("", tipo))[1].capitalize()
    await ctx.robot.luz("alarma", parpadeo=True)
    await ctx.robot.sonido("alarma")
    ctx.log(f"{anomalia.id} · {titulo}: {que}. {lugar}", "alerta")
    await ctx.actualizar_gemelo("alarma", forzar=True)
    foto = await ctx.percepcion.foto(f"{anomalia.id} · {titulo} · Ronda {gemelo.ronda}",
                                     resaltar=None if tipo == "desaparecido" else clase)
    plano = dibujar_plano(gemelo, marcar=(x, y), etiqueta=f"{anomalia.id} · {que}", titulo=f"{anomalia.id} · {titulo}",
                          subtitulo=f"{lugar} · {coordenadas}")
    ctx.guardar_adjuntos(anomalia, foto, plano)
    await ctx.notificador.enviar_alerta(anomalia, texto, foto, plano)
    await ctx.actualizar_gemelo("ronda", forzar=True)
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
        if intrusos_en_zona(self.ctx.gemelo, pose, observacion):
            self.intruso_visto = True
            return True
        for objeto, punto in objetos_vigilados(self.ctx.gemelo, pose, observacion):
            self.vistos.anadir(objeto.clase, *punto, ancho=objeto.ancho_cm, alto=objeto.alto_cm)
        return False

    def _pendiente_en(self, tipo, x, y):
        """Alerta del mismo tipo, aún sin atender, en ese sitio (de esta ronda o de una anterior)."""
        return next((a for a in self.ctx.gemelo.anomalias if a.tipo == tipo and a.estado == "pendiente" and
                     distancia(a.x, a.y, x, y) <= config.RADIO_MISMO_OBJETO_CM), None)

    def _ya_avisado(self, objeto):
        return any(distancia(a.x, a.y, objeto.x, objeto.y) <= config.RADIO_MISMO_OBJETO_CM for a in self.avisados)

    async def _vigilar_nodo(self):
        """Barrido en el nodo: persecución si hay intruso; confirmación y aviso de objetos nuevos."""
        ctx = self.ctx
        self.intruso_visto = False
        await barrido(ctx, self._al_observar)
        if self.intruso_visto:
            self.resumen["intrusos"] += 1
            await perseguir(ctx)
            pose = await ctx.pose()
            cercano = ctx.grafo.mas_cercano(pose.x, pose.y)
            ctx.log(f"Vuelvo a la ronda por {cercano.nombre} y me relocalizo.", "tenue")
            ctx.nodo_actual = cercano.nombre
            await ir_a_nodo(ctx, cercano.nombre)
            return
        for objeto in list(self.vistos.objetos):
            if self._ya_avisado(objeto) or not es_nuevo(objeto, ctx.gemelo.obras, config.RADIO_MISMO_OBJETO_CM):
                continue
            self.avisados.append(objeto)
            pendiente = self._pendiente_en("nuevo", objeto.x, objeto.y)
            if pendiente:
                ctx.log(f"Sigue ahí lo de {pendiente.id} (sin atender): no repito el aviso.", "tenue")
                continue
            await ctx.robot.luz("aviso")
            que = mensajes.describir(objeto.clase, objeto.ancho, objeto.alto)
            ctx.log(f"Veo algo nuevo ({que}): me acerco a confirmarlo.", "aviso")
            if await _confirmar(ctx, objeto) < 2:
                ctx.log("No se confirma: no aviso.", "tenue")
                continue
            self.resumen["nuevos"] += 1
            que = mensajes.describir(objeto.clase, objeto.ancho, objeto.alto)
            await alertar(ctx, "nuevo", objeto.clase, objeto.x, objeto.y, que, ancho=objeto.ancho, alto=objeto.alto)

    def _revisada(self, obra):
        """Una obra solo cuenta como desaparecida si en esta ronda se ha visitado algún nodo cerca de ella."""
        alcance = 0.8 * config.ALCANCE_OBJETOS_CM
        return any(distancia(x, y, obra.x, obra.y) <= alcance for x, y in self.visitados)

    async def _revisar_desaparecidas(self):
        ctx = self.ctx
        candidatas = desaparecidas(ctx.gemelo.obras, self.vistos.objetos, config.RADIO_MISMO_OBJETO_CM)
        for obra in [o for o in candidatas if self._revisada(o)]:
            pendiente = self._pendiente_en("desaparecido", obra.x, obra.y)
            if pendiente:
                self.resumen["desaparecidos"] += 1
                ctx.log(f"«{obra.nombre}» sigue faltando ({pendiente.id}, sin atender): no repito el aviso.", "aviso")
                continue
            cercano = min(ctx.grafo.nodos.values(), key=lambda n: distancia(n.x, n.y, obra.x, obra.y))
            if await ir_a_nodo(ctx, cercano.nombre, relocalizar_al_llegar=False):
                await piloto.mirar_a(ctx.robot, ctx.localizador, obra.x, obra.y)
                await observar_quieto(ctx)
            self.resumen["desaparecidos"] += 1
            medida = mensajes.tamano(obra.ancho, obra.alto)
            extra = (f"Medía unos {medida}. " if medida else "") + "No está donde la dejé en el mapa de referencia."
            await alertar(ctx, "desaparecido", obra.clase, obra.x, obra.y, f"«{obra.nombre}»", excluir_obra=obra.id,
                          extra=extra, ancho=obra.ancho, alto=obra.alto)

    async def _cerrar(self, inicio_reloj, inicio_robot, correcciones_previas):
        """Resumen, plano con el recorrido e informe HTML de la ronda."""
        ctx = self.ctx
        self.resumen["bloqueos"] = sum(a.bloqueada for a in ctx.grafo.aristas.values())
        self.resumen["duracion_s"] = ctx.robot.ahora() - inicio_robot
        self.resumen["inicio"] = inicio_reloj
        nuevas = ctx.localizador.correcciones[correcciones_previas:]
        if nuevas:
            self.resumen["correccion_media_cm"] = sum(c[0] for c in nuevas) / len(nuevas)
        texto = mensajes.resumen_ronda(self.resumen)
        ctx.log(mensajes.plano(texto).replace("\n", " · "), "ok")
        await ctx.actualizar_gemelo("ronda terminada", copia_de_ronda=True)
        await ctx.notificador.enviar_texto(texto)
        ruta, datos = generar_informe(ctx.gemelo, self.resumen, ctx.carpeta_datos)
        self.resumen["informe"] = str(ruta)
        await ctx.notificador.enviar_documento(ruta.name, datos, f"📄 Informe de la ronda {self.numero}")

    async def ejecutar(self):
        """Hace la ronda. Devuelve «ok» si termina, «bateria» si hay que cargar o «base» si se lo han ordenado."""
        ctx = self.ctx
        inicio_reloj, inicio_robot = time.time(), ctx.robot.ahora()
        correcciones_previas = len(ctx.localizador.correcciones)
        ctx.gemelo.ronda = self.numero
        if ctx.al_empezar_ronda:
            ctx.al_empezar_ronda(self.numero)
        ctx.grafo.desbloquear_todas()
        await ctx.robot.luz("ronda")
        ctx.log(f"Empieza la ronda {self.numero}.", "mapa")
        orden = [ctx.nodo_actual] + ctx.grafo.recorrido_ronda(ctx.nodo_actual)
        for destino in [n for n in orden if n != "BASE"]:
            await procesar_decisiones(ctx)
            if ctx.robot.orden == "base":
                ctx.log("Orden de volver a la base: interrumpo la ronda.", "aviso")
                await self._cerrar(inicio_reloj, inicio_robot, correcciones_previas)
                return "base"
            if await ctx.robot.bateria() < config.BATERIA_MINIMA_PCT:
                ctx.log("Batería baja: interrumpo la ronda y vuelvo a la base.", "aviso")
                await self._cerrar(inicio_reloj, inicio_robot, correcciones_previas)
                return "bateria"
            if not await ir_a_nodo(ctx, destino):
                if ctx.robot.orden != "base":
                    ctx.log(f"No he podido llegar a {destino}.", "aviso")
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
        await self._cerrar(inicio_reloj, inicio_robot, correcciones_previas)
        return "ok"
