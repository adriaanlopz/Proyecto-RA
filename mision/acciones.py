"""Acciones básicas de la misión: barrido de 360°, relocalización con una marca y navegación por el grafo."""
import config
from nucleo.geometria import distancia, pose_desde_marca
from robot import piloto


async def observar_quieto(ctx):
    """Observa con el robot parado: dos imágenes seguidas para que la detección de movimiento funcione."""
    await ctx.robot.parar()
    await ctx.robot.esperar(0.3)
    await ctx.percepcion.observar(quieto=True)
    await ctx.robot.esperar(0.3)
    return await ctx.percepcion.observar(quieto=True)


async def barrido(ctx, al_observar=None, pasos=None):
    """Gira 360° en pasos y observa en cada uno. Devuelve [(pose del mapa, observación)].

    Si al_observar(pose, observacion) devuelve True, el barrido se interrumpe (por ejemplo, por un intruso).
    """
    pasos = pasos or config.PASOS_BARRIDO
    vistas = []
    for _ in range(pasos):
        await ctx.robot.esperar_si_pausado()
        if ctx.robot.orden == "base":
            break
        observacion = await observar_quieto(ctx)
        pose = await ctx.pose()
        vistas.append((pose, observacion))
        if al_observar and al_observar(pose, observacion):
            break
        await ctx.robot.girar(360.0 / pasos)
    return vistas


async def ver_marca(ctx, id_marca, intentos=3):
    """Mediana de varias lecturas de una marca concreta, o None si no se ve."""
    lecturas = []
    for _ in range(intentos):
        observacion = await observar_quieto(ctx)
        lecturas += [m for m in observacion.marcas if m.id == id_marca]
    if not lecturas:
        return None
    return sorted(lecturas, key=lambda m: m.distancia)[len(lecturas) // 2]


async def relocalizar(ctx, nodo):
    """Mira la marca del nodo y corrige la pose del robot con ella. Devuelve True si la ha visto."""
    if nodo.marca is None or nodo.marca_x is None:
        return False
    await piloto.mirar_a(ctx.robot, ctx.localizador, nodo.marca_x, nodo.marca_y)
    marca = await ver_marca(ctx, nodo.marca)
    if marca is None:
        ctx.log(f"No veo la marca de {nodo.nombre}: sigo con la odometría.", "aviso")
        return False
    odo = await ctx.robot.leer_pose()
    real = pose_desde_marca(marca, nodo.marca_x, nodo.marca_y, nodo.marca_theta, config.CAMARA_A_CENTRO_CM,
                            theta_aprox=ctx.localizador.a_mapa(odo).theta)
    correccion = ctx.localizador.corregir(odo, real)
    if correccion is None:
        ctx.log(f"Lectura de la marca de {nodo.nombre} poco creíble: no se aplica.", "aviso")
        return False
    ctx.log(f"Relocalizado en {nodo.nombre}: corrección de {correccion[0]:.1f} cm y {correccion[1]:.1f}°.", "tenue")
    return True


async def ir_a_punto(ctx, x, y):
    return await piloto.ir_a(ctx.robot, ctx.localizador, x, y)


async def ir_a_nodo(ctx, destino, relocalizar_al_llegar=True):
    """Va al nodo destino por el camino más corto. Si un tramo está bloqueado, lo marca y replanifica."""
    grafo = ctx.grafo
    for _ in range(len(grafo.aristas) + 1):
        pose = await ctx.pose()
        origen = ctx.nodo_actual
        nodo_origen = grafo.nodos[origen]
        if distancia(pose.x, pose.y, nodo_origen.x, nodo_origen.y) > 3 * config.TOLERANCIA_LLEGADA_CM:
            origen = grafo.mas_cercano(pose.x, pose.y).nombre
            resultado = await ir_a_punto(ctx, grafo.nodos[origen].x, grafo.nodos[origen].y)
            if resultado == piloto.CANCELADO:
                return False
            if resultado != piloto.OK:
                ctx.log(f"No puedo volver a {origen} ({resultado}).", "aviso")
                return False
            ctx.nodo_actual = origen
        camino, coste = grafo.dijkstra(origen, destino)
        if not camino:
            ctx.log(f"No hay camino de {origen} a {destino}.", "aviso")
            return False
        bloqueado = False
        for siguiente in camino[1:]:
            nodo = grafo.nodos[siguiente]
            resultado = await ir_a_punto(ctx, nodo.x, nodo.y)
            if resultado == piloto.CANCELADO:
                return False
            if resultado == piloto.LEVANTADO:
                await ctx.notificador.enviar_texto("⚠️ <b>Me han levantado del suelo.</b> Al dejarme, me relocalizo.")
                ctx.log("El robot ha sido levantado.", "alerta")
                return False
            if resultado != piloto.OK:
                ctx.log(f"Tramo {ctx.nodo_actual} - {siguiente} bloqueado ({resultado}): replanifico.", "aviso")
                grafo.bloquear(ctx.nodo_actual, siguiente)
                await ctx.notificador.enviar_texto(f"⚠️ <b>Paso bloqueado</b> entre {ctx.nodo_actual} y {siguiente}: "
                                                   "busco otro camino.")
                bloqueado = True
                break
            ctx.nodo_actual = siguiente
            await ctx.actualizar_gemelo()
        if not bloqueado:
            if relocalizar_al_llegar:
                await relocalizar(ctx, grafo.nodos[destino])
            return True
    return False
