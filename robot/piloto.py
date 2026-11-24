"""Piloto reactivo: lleva al robot a un punto del mapa esquivando obstáculos con los IR.

Es la idea de los campos de potencial de la Lab 01: una atracción hacia la meta (giro proporcional al error
de rumbo) y una repulsión lateral de los sensores IR que ven algo cerca.

Con un obstáculo justo delante, los campos de potencial se quedan atascados (la atracción y la repulsión se
anulan). Por eso, en ese caso, el robot lo rodea: se para, gira hacia el lado más libre hasta dejar de verlo,
avanza un tramo vigilando con los IR y vuelve a ir hacia la meta. Si después de varios intentos sigue sin pasar,
devuelve «bloqueado» para que el planificador busque otro camino.

Las distancias de seguridad tienen margen porque el portátil, cuadrado, sobresale por las esquinas del robot.
"""
import math

import config
from nucleo.geometria import distancia, normalizar_angulo, rumbo_hacia
from robot.base import ANGULOS_IR

OK, BLOQUEADO, CHOQUE, LEVANTADO, TIEMPO, CANCELADO = "ok", "bloqueado", "choque", "levantado", "tiempo", "cancelado"


GIRO_ANTES_DE_AVANZAR_GRADOS = 30.0
"""Si la meta queda a más de este ángulo, primero gira en el sitio y luego avanza (en sitios estrechos, avanzar
torcido le llevaba contra las paredes)."""



def _limitar(valor, maximo):
    return max(-maximo, min(maximo, valor))


def ley_de_control(pose, x, y, distancias_ir, v_max):
    """Velocidades (v cm/s, w grados/s) y distancia delantera libre para ir hacia (x, y).

    Es una función pura para poder probarla sin robot.

    La repulsión de los IR solo se aplica cuando el robot avanza. El Create 3 es redondo: girar en el sitio nunca le
    hace chocar, así que si tiene la meta detrás gira hacia ella aunque tenga paredes cerca. Antes la repulsión de las
    paredes laterales se oponía al giro y, en un sitio estrecho (la sala de Da Vinci), se quedaba girando a un lado y
    a otro sin salir.
    """
    error = rumbo_hacia(pose, x, y)
    delante = _delante(distancias_ir)
    v = v_max * max(0.0, math.cos(math.radians(error)))
    if abs(error) > GIRO_ANTES_DE_AVANZAR_GRADOS:
        v = 0.0
    if delante < config.D_FRENADA_CM:
        frenada = (delante - config.D_PARADA_CM) / (config.D_FRENADA_CM - config.D_PARADA_CM)
        v *= max(0.0, min(1.0, frenada))
    restante = distancia(pose.x, pose.y, x, y)
    v = min(v, max(4.0, restante))
    w = config.GANANCIA_GIRO * error
    if v > 0.0:
        repulsion = 0.0
        for angulo, d in zip(ANGULOS_IR, distancias_ir):
            if d < config.D_FRENADA_CM:
                fuerza = 1.0 / max(d, 1.0) - 1.0 / config.D_FRENADA_CM
                repulsion -= math.copysign(1.0, angulo if angulo != 0 else 1.0) * fuerza
        w += config.GANANCIA_REPULSION * repulsion
    w = _limitar(w, config.VELOCIDAD_GIRO_MAX_GRADOS_S)
    return v, w, delante


MARGEN_LATERAL_CM = 4.0
"""Lo que se deja a cada lado del robot: algo que queda más a un lado no está en su camino."""


def _delante(distancias_ir):
    """Distancia libre hacia delante, contando solo lo que está en el pasillo que va a barrer el robot.

    Cada IR ve un punto; se pasa a coordenadas del robot (x hacia delante, y a la izquierda). Si ese punto queda a un
    lado, más allá del radio del robot y un margen, no estorba aunque esté cerca: así pasa por pasillos estrechos
    (unos 40 cm para un robot de 34) con la pared a pocos centímetros, en vez de creer que tiene un obstáculo delante.
    """
    libre = math.inf
    radio = config.RADIO_ROBOT_CM
    for angulo, d in zip(ANGULOS_IR, distancias_ir):
        if math.isinf(d) or abs(angulo) > 50.0:
            continue
        alcance = radio + d
        px = alcance * math.cos(math.radians(angulo))
        py = abs(alcance * math.sin(math.radians(angulo)))
        if py >= radio + MARGEN_LATERAL_CM:
            continue
        frente = math.sqrt(radio * radio - py * py) if py < radio else 0.0
        libre = min(libre, max(0.0, px - frente))
    return libre


def lado_libre(distancias_ir):
    """+1 si hay más sitio a la izquierda y -1 si lo hay a la derecha, según los IR laterales."""
    izquierda = sum(min(d, 60.0) for a, d in zip(ANGULOS_IR, distancias_ir) if a > 0)
    derecha = sum(min(d, 60.0) for a, d in zip(ANGULOS_IR, distancias_ir) if a < 0)
    return 1.0 if izquierda >= derecha else -1.0


async def rodear(robot, distancias_ir):
    """Esquiva un obstáculo que tiene justo delante. Devuelve True si ha conseguido apartarse de él."""
    sentido = lado_libre(distancias_ir)
    await robot.parar()
    girado = 0.0
    while _delante(await robot.leer_ir()) <= config.D_FRENADA_CM:
        if girado >= config.GIRO_MAX_RODEO_GRADOS:
            return False
        await robot.girar(sentido * 15.0)
        girado += 15.0
    await robot.girar(sentido * config.GIRO_EXTRA_RODEO_GRADOS)
    inicio = await robot.leer_pose()
    while True:
        pose = await robot.leer_pose()
        if math.hypot(pose.x - inicio.x, pose.y - inicio.y) >= config.PASO_RODEO_CM:
            break
        if robot.choque or _delante(await robot.leer_ir()) <= config.D_PARADA_CM:
            break
        await robot.velocidades(config.VELOCIDAD_RONDA_CM_S, 0.0)
        await robot.esperar(config.PERIODO_CONTROL_S)
    await robot.parar()
    return not robot.choque


async def ir_a(robot, localizador, x, y, v_max=None, tolerancia=None, tiempo_max=None):
    """Lleva el robot hasta (x, y) en el mapa. Devuelve OK, BLOQUEADO, CHOQUE, LEVANTADO, TIEMPO o CANCELADO.

    Respeta las órdenes de las personas: con «pausa» se para y espera; con «base» abandona el tramo.
    """
    v_max = v_max or config.VELOCIDAD_RONDA_CM_S
    tolerancia = tolerancia or config.TOLERANCIA_LLEGADA_CM
    tiempo_max = tiempo_max or config.TIEMPO_MAX_TRAMO_S
    inicio = robot.ahora()
    parado_desde = None
    rodeos = 0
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
        if delante < config.D_FRENADA_CM and abs(rumbo_hacia(pose, x, y)) < 20.0 and \
                distancia(pose.x, pose.y, x, y) > delante + 10.0 and rodeos < config.MAX_RODEOS:
            rodeos += 1
            if not await rodear(robot, ir):
                await robot.parar()
                return CHOQUE if robot.choque else BLOQUEADO
            parado_desde = None
            continue
        if delante <= config.D_PARADA_CM and abs(rumbo_hacia(pose, x, y)) < 60.0:
            parado_desde = parado_desde if parado_desde is not None else robot.ahora()
            if robot.ahora() - parado_desde > 3.0:
                await robot.parar()
                if distancia(pose.x, pose.y, x, y) <= config.D_PARADA_CM + tolerancia:
                    return OK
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
