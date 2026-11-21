"""Ejecuta el protocolo de persecución sobre el robot: confirma, avisa, sigue al intruso y vuelve."""
import config
from avisos.plano import dibujar_plano
from nucleo.geometria import distancia
from persecucion.protocolo import EstadoPersecucion, Parametros, ProtocoloPersecucion
from robot.base import ANGULOS_IR
from vigilancia.localizacion import describir_ubicacion, posicion_objeto

MOTIVOS = {
    "descartado": "falsa alarma: el movimiento no se ha confirmado",
    "tiempo": f"se ha agotado el tiempo máximo ({config.TIEMPO_MAX_PERSECUCION_S:.0f} s)",
    "perdido": "le he perdido la pista",
    "zona": "ha salido de la zona vigilada",
}


def _elegir(intrusos):
    conocidos = [o for o in intrusos if o.distancia is not None]
    return min(conocidos, key=lambda o: o.distancia) if conocidos else (intrusos[0] if intrusos else None)


async def perseguir(ctx):
    """Bucle de persecución. Devuelve el motivo de fin («descartado», «tiempo», «perdido» o «zona»)."""
    robot, gemelo = ctx.robot, ctx.gemelo
    protocolo = ProtocoloPersecucion(Parametros.desde_config(config), robot.ahora())
    anomalia, primera, ultima, clase = None, None, None, "intruso"
    await robot.luz("persecucion", parpadeo=True)
    ctx.log("Algo se mueve: confirmando si es un intruso.")
    while True:
        observacion = await ctx.percepcion.observar(quieto=protocolo.estado == EstadoPersecucion.CONFIRMANDO)
        pose = await ctx.pose()
        objetivo = _elegir(observacion.intrusos(config.CLASES_INTRUSO))
        medida = None
        if objetivo:
            clase = objetivo.clase
            medida = (objetivo.rumbo, objetivo.distancia)
            punto = posicion_objeto(pose, objetivo, config.CAMARA_A_CENTRO_CM)
            if punto:
                ultima = punto
                primera = primera or punto
                gemelo.intruso = {"x": round(punto[0], 1), "y": round(punto[1], 1), "clase": clase}
        dentro = gemelo.dentro_del_museo(pose.x, pose.y, margen=-30.0)
        comando = protocolo.actualizar(robot.ahora(), medida, dentro)

        ir = await robot.leer_ir()
        delante = min(d for a, d in zip(ANGULOS_IR, ir) if abs(a) <= 25.0)
        v = comando.v if delante > config.D_FRENADA_CM and not robot.choque else 0.0
        await robot.velocidades(v, comando.w)

        for aviso in comando.avisos:
            if aviso == "inicio":
                await robot.sonido("alarma")
                x, y = ultima or (pose.x, pose.y)
                texto_ubicacion = describir_ubicacion(gemelo, x, y)
                anomalia = gemelo.nueva_anomalia("intruso", clase, x, y, texto_ubicacion, robot.ahora())
                texto = f"🚨 Intruso detectado ({clase}) en {texto_ubicacion}. Le sigo y voy informando."
                ctx.log(texto)
                await ctx.notificador.enviar_alerta(anomalia, texto, await ctx.percepcion.foto(),
                                                    dibujar_plano(gemelo, marcar=(x, y), titulo=f"{anomalia.id}: intruso"))
            elif aviso == "posicion" and ultima:
                texto = f"📍 El intruso está en {describir_ubicacion(gemelo, *ultima)}."
                ctx.log(texto)
                await ctx.notificador.enviar_texto(texto)
            elif aviso == "perdido":
                ctx.log("He perdido de vista al intruso: lo busco girando.")
        await ctx.actualizar_gemelo("persiguiendo")
        if comando.estado == EstadoPersecucion.TERMINADA:
            break
        await robot.esperar(config.PERIODO_CONTROL_S)

    await robot.parar()
    motivo = protocolo.motivo_fin
    if anomalia:
        resumen = f"Fin de la persecución: {MOTIVOS.get(motivo, motivo)}."
        if ultima:
            sala = gemelo.sala_de(*ultima)
            recorrido = distancia(*primera, *ultima) if primera else 0.0
            resumen += f" Última posición: {describir_ubicacion(gemelo, *ultima)}"
            resumen += f", hacia {sala}." if sala else "."
            metros = f"{recorrido / 100:.1f}".replace(".", ",")
            resumen += f" Recorrido del intruso: {metros} m."
        ctx.log(resumen)
        await ctx.notificador.enviar_texto(f"🏁 {resumen}")
    else:
        ctx.log(f"Persecución cancelada: {MOTIVOS.get(motivo, motivo)}.")
    gemelo.intruso = None
    await robot.luz("ronda")
    return motivo
