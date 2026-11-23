"""Ejecuta el protocolo de persecución sobre el robot: confirma, avisa, sigue al intruso y vuelve.

Durante la persecución guarda la trayectoria del intruso en el gemelo (el visor la dibuja en directo) y, al
terminar, envía un plano con el camino que ha seguido.
"""
import config
from avisos import mensajes
from avisos.plano import dibujar_plano
from nucleo.geometria import distancia
from persecucion.protocolo import EstadoPersecucion, Parametros, ProtocoloPersecucion
from robot.base import ANGULOS_IR
from vigilancia.zona import intrusos_en_zona, objetos_cerca_de

MOTIVOS = {
    "descartado": "falsa alarma, el movimiento no se ha confirmado",
    "tiempo": f"se ha agotado el tiempo máximo ({config.TIEMPO_MAX_PERSECUCION_S:.0f} s)",
    "perdido": "le he perdido la pista",
    "zona": "ha salido de la zona vigilada",
    "orden": "detenida por una orden desde Telegram",
}


def _elegir(candidatos):
    """El intruso más cercano de los que están dentro del museo: [(objeto, punto)] → (objeto, punto) o None."""
    return min(candidatos, key=lambda c: c[0].distancia) if candidatos else None


def _plano_seguimiento(gemelo, anomalia, trayectoria, subtitulo):
    """Plano con el camino del intruso hasta ahora y una diana en su última posición."""
    ultima = trayectoria[-1] if trayectoria else None
    return dibujar_plano(gemelo, trayectoria=trayectoria or None, marcar=ultima,
                         titulo=f"{anomalia.id if anomalia else 'Intruso'} · Persecución", subtitulo=subtitulo)


async def _avisar_inicio(ctx, clase, punto, pose):
    gemelo = ctx.gemelo
    x, y = punto or (pose.x, pose.y)
    lugar, coordenadas = mensajes.ubicacion(gemelo, x, y)
    anomalia = gemelo.nueva_anomalia("intruso", clase, x, y, f"{lugar} ({coordenadas})", ctx.robot.ahora())
    await ctx.robot.sonido("alarma")
    que = mensajes.describir(clase, en_movimiento=clase == config.CLASE_OBJETO)
    anomalia.que = que
    ctx.log(f"{anomalia.id} · Intruso ({que}) en {lugar}: le sigo.", "alerta")
    foto = await ctx.percepcion.foto(f"{anomalia.id} · Intruso · Ronda {gemelo.ronda}", resaltar=clase)
    plano = dibujar_plano(gemelo, marcar=(x, y), etiqueta=f"{anomalia.id} · intruso", titulo=f"{anomalia.id} · Intruso",
                          subtitulo=f"{lugar} · {coordenadas}")
    ctx.guardar_adjuntos(anomalia, foto, plano)
    texto = mensajes.alerta(anomalia, que, lugar, coordenadas, "Le sigo y aviso de su posición cada 5 s.")
    await ctx.notificador.enviar_alerta(anomalia, texto, foto, plano)
    return anomalia


async def perseguir(ctx):
    """Bucle de persecución. Devuelve el motivo de fin («descartado», «tiempo», «perdido» o «zona»)."""
    robot, gemelo = ctx.robot, ctx.gemelo
    protocolo = ProtocoloPersecucion(Parametros.desde_config(config), robot.ahora())
    anomalia, clase, trayectoria, seguimiento = None, "intruso", [], None
    robot.limpiar_eventos()
    await robot.luz("persecucion", parpadeo=True)
    ctx.log("Algo se mueve: confirmando si es un intruso.", "persecucion")
    while True:
        observacion = await ctx.percepcion.observar(quieto=protocolo.estado == EstadoPersecucion.CONFIRMANDO)
        pose = await ctx.pose()
        elegido = _elegir(intrusos_en_zona(gemelo, pose, observacion))
        if elegido is None and trayectoria and protocolo.estado != EstadoPersecucion.CONFIRMANDO:
            cercanos = objetos_cerca_de(gemelo, pose, observacion, trayectoria[-1], config.RADIO_SEGUIMIENTO_CM)
            elegido = cercanos[0] if cercanos else None
        medida = None
        if elegido:
            objetivo, punto = elegido
            clase = objetivo.clase
            medida = (objetivo.rumbo, objetivo.distancia)
            if not trayectoria or distancia(*trayectoria[-1], *punto) > 8.0:
                trayectoria.append((round(punto[0], 1), round(punto[1], 1)))
                gemelo.intruso = {"x": trayectoria[-1][0], "y": trayectoria[-1][1], "clase": clase,
                                  "rastro": trayectoria[-60:]}
        dentro = gemelo.dentro_del_museo(pose.x, pose.y, margen=-30.0)
        comando = protocolo.actualizar(robot.ahora(), medida, dentro)

        ir = await robot.leer_ir()
        delante = min(d for a, d in zip(ANGULOS_IR, ir) if abs(a) <= 25.0)
        v = comando.v if delante > config.D_FRENADA_CM and not robot.choque else 0.0
        await robot.velocidades(v, comando.w)

        for aviso in comando.avisos:
            if aviso == "inicio":
                anomalia = await _avisar_inicio(ctx, clase, trayectoria[-1] if trayectoria else None, pose)
                seguimiento = await ctx.notificador.enviar_seguimiento(
                    _plano_seguimiento(gemelo, anomalia, trayectoria, "Seguimiento en directo"),
                    f"📡 <b>{anomalia.id} · Seguimiento en directo</b>: este mensaje se actualiza cada "
                    f"{config.INTERVALO_AVISO_POSICION_S:.0f} s.")
            elif aviso == "posicion" and trayectoria:
                lugar, coordenadas = mensajes.ubicacion(gemelo, *trayectoria[-1])
                ctx.log(f"Intruso en {lugar} ({coordenadas}).", "persecucion")
                texto = (f"📡 <b>{anomalia.id if anomalia else ''} · Seguimiento en directo</b>\n"
                         + mensajes.posicion_intruso(lugar, coordenadas))
                plano = _plano_seguimiento(gemelo, anomalia, trayectoria, f"{lugar} · {coordenadas}")
                await ctx.notificador.actualizar_seguimiento(seguimiento, plano, texto)
            elif aviso == "perdido":
                ctx.log("He perdido de vista al intruso: lo busco girando.", "persecucion")
        await ctx.actualizar_gemelo("persiguiendo")
        if comando.estado == EstadoPersecucion.TERMINADA:
            break
        if robot.orden in ("pausa", "base"):
            protocolo.estado, protocolo.motivo_fin = EstadoPersecucion.TERMINADA, "orden"
            break
        await robot.esperar(config.PERIODO_CONTROL_S)

    await robot.parar()
    motivo = protocolo.motivo_fin
    if anomalia:
        anomalia.trayectoria = [list(p) for p in trayectoria]
        texto_motivo = MOTIVOS.get(motivo, motivo)
        if trayectoria:
            ultima = trayectoria[-1]
            lugar, coordenadas = mensajes.ubicacion(gemelo, *ultima)
            recorrido = sum(distancia(*a, *b) for a, b in zip(trayectoria, trayectoria[1:]))
            texto = mensajes.fin_persecucion(texto_motivo, lugar, coordenadas, gemelo.sala_de(*ultima), recorrido)
            plano = dibujar_plano(gemelo, trayectoria=trayectoria, titulo=f"{anomalia.id} · Huida del intruso",
                                  subtitulo=f"Recorrido de {mensajes.metros(recorrido)} m · {texto_motivo}")
            ctx.log(mensajes.plano(texto).replace("\n", " · "), "persecucion")
            if seguimiento is not None:
                await ctx.notificador.actualizar_seguimiento(seguimiento, plano, texto)
            else:
                await ctx.notificador.enviar_imagen(plano, texto)
        else:
            texto = mensajes.fin_persecucion(texto_motivo)
            ctx.log(mensajes.plano(texto), "persecucion")
            await ctx.notificador.enviar_texto(texto)
    else:
        ctx.log(f"Persecución cancelada: {MOTIVOS.get(motivo, motivo)}.", "tenue")
    gemelo.intruso = None
    await robot.luz("ronda")
    return motivo
