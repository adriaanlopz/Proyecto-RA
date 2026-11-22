"""Piloto reactivo: lleva al robot a un punto del mapa esquivando obstáculos con los IR.

Es la idea de los campos de potencial de la Lab 01: una atracción hacia la meta (giro proporcional al error
de rumbo) y una repulsión lateral de los sensores IR que ven algo cerca. Si hay un obstáculo justo delante,
frena y, si no hay hueco, devuelve «bloqueado» para que el planificador busque otro camino.
"""
import math

import config
from nucleo.geometria import distancia, normalizar_angulo, rumbo_hacia
from robot.base import ANGULOS_IR

OK, BLOQUEADO, CHOQUE, LEVANTADO, TIEMPO, CANCELADO = "ok", "bloqueado", "choque", "levantado", "tiempo", "cancelado"


def _limitar(valor, maximo):
    return max(-maximo, min(maximo, valor))


def ley_de_control(pose, x, y, distancias_ir, v_max):
    """Velocidades (v cm/s, w grados/s) y distancia delantera mínima para ir hacia (x, y).

    Es una función pura para poder probarla sin robot.
    """
    error = rumbo_hacia(pose, x, y)
    w = config.GANANCIA_GIRO * error
    repulsion = 0.0
    for angulo, d in zip(ANGULOS_IR, distancias_ir):
        if d < config.D_FRENADA_CM:
            fuerza = 1.0 / max(d, 1.0) - 1.0 / config.D_FRENADA_CM
            repulsion -= math.copysign(1.0, angulo if angulo != 0 else 1.0) * fuerza
    w += config.GANANCIA_REPULSION * repulsion
    w = _limitar(w, config.VELOCIDAD_GIRO_MAX_GRADOS_S)
    delante = min(d for a, d in zip(ANGULOS_IR, distancias_ir) if abs(a) <= 25.0)
    v = v_max * max(0.0, math.cos(math.radians(error)))
    if abs(error) > 45.0:
        v = 0.0
    if delante < config.D_FRENADA_CM:
        frenada = (delante - config.D_PARADA_CM) / (config.D_FRENADA_CM - config.D_PARADA_CM)
        v *= max(0.0, min(1.0, frenada))
    restante = distancia(pose.x, pose.y, x, y)
    v = min(v, max(4.0, restante))
    return v, w, delante


async def ir_a(robot, localizador, x, y, v_max=None, tolerancia=None, tiempo_max=None):
    """Lleva el robot hasta (x, y) en el mapa. Devuelve OK, BLOQUEADO, CHOQUE, LEVANTADO, TIEMPO o CANCELADO.

    Respeta las órdenes de las personas: con «pausa» se para y espera; con «base» abandona el tramo.
    """
    v_max = v_max or config.VELOCIDAD_RONDA_CM_S
    tolerancia = tolerancia or config.TOLERANCIA_LLEGADA_CM
    tiempo_max = tiempo_max or config.TIEMPO_MAX_TRAMO_S
    inicio = robot.ahora()
    parado_desde = None
    robot.limpiar_eventos()
    while True:
        if robot.orden == "base":
            await robot.parar()
            return CANCELADO
        if robot.orden == "pausa":
            pausa = robot.ahora()
            await robot.esperar_si_pausado()
            inicio += robot.ahora() - pausa
            continue
        pose = localizador.a_mapa(await robot.leer_pose())
        if distancia(pose.x, pose.y, x, y) <= tolerancia:
            await robot.parar()
            return OK
        if robot.levantado:
            await robot.parar()
            return LEVANTADO
        if robot.choque:
            await robot.parar()
            await robot.avanzar(-10)
            return CHOQUE
        if robot.ahora() - inicio > tiempo_max:
            await robot.parar()
            return TIEMPO
        ir = await robot.leer_ir()
        v, w, delante = ley_de_control(pose, x, y, ir, v_max)
        if delante <= config.D_PARADA_CM and abs(rumbo_hacia(pose, x, y)) < 60.0:
            parado_desde = parado_desde if parado_desde is not None else robot.ahora()
            if robot.ahora() - parado_desde > 3.0:
                await robot.parar()
                return BLOQUEADO
        else:
            parado_desde = None
        await robot.velocidades(v, w)
        await robot.esperar(config.PERIODO_CONTROL_S)


async def orientar(robot, localizador, theta_mapa):
    """Gira el robot en el sitio hasta mirar en la dirección theta_mapa (grados del mapa)."""
    pose = localizador.a_mapa(await robot.leer_pose())
    giro = normalizar_angulo(theta_mapa - pose.theta)
    if abs(giro) > 1.0:
        await robot.girar(giro)


async def mirar_a(robot, localizador, x, y):
    """Gira el robot en el sitio hasta mirar al punto (x, y) del mapa."""
    pose = localizador.a_mapa(await robot.leer_pose())
    await orientar(robot, localizador, math.degrees(math.atan2(y - pose.y, x - pose.x)))
