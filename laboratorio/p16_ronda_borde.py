"""P16 · Ronda por el borde con el plano medido: a MARGEN cm de todas las paredes y lo más rápido posible.

  - Ruta: con el plano (museo.json) calcula el camino que pasa a radio + MARGEN de todas las paredes (mapa de
    distancias de OpenCV) y lo recorre en sentido antihorario, con las paredes a la derecha, como P15.
  - Velocidad: VELOCIDAD_MAX en las rectas; frena antes de las esquinas y de los extremos de pared (perfil calculado
    con el plano, frenada máxima FRENADA_CM_S2).
  - Posición: la odometría se corrige con el IR de la derecha y el de delante, comparando lo que miden con lo que
    dice el plano (solo si se parecen, para no fiarse de lecturas malas).
  - Seguridad: algo delante a menos de 7 cm o el parachoques → para, retrocede 3 cm y sigue despacio.
  - El mapa en directo se dibuja aparte, sin frenar el bucle de control. Guarda los datos cada 20 s y al final.

    python -m laboratorio.p16_ronda_borde
    python -m laboratorio.p16_ronda_borde --margen 8 --velocidad 20
"""
import argparse
import asyncio
import json
import math
import time

import cv2
import numpy as np

import config
from laboratorio.comun import con_robot, modo_sin_portatil
from laboratorio.navegacion import salida_de
from laboratorio.ruta_ensenada import Vista
from mapa.localizador import Localizador
from nucleo.geometria import normalizar_angulo
from nucleo.tipos import Pose

ANGULOS_IR = (-75, -50, -25, 0, 25, 50, 75)
VELOCIDAD_LENTA = 10.0
FRENADA_CM_S2 = 50.0
PASO_CM = 2.0
MARGEN_EXTRA_ESQUINAS_CM = 6.0
CARPETA = config.DATOS / "recorridos"


def argumentos():
    p = argparse.ArgumentParser()
    p.add_argument("--margen", type=float, default=5.0, help="cm entre el robot y la pared")
    p.add_argument("--velocidad", type=float, default=30.0, help="cm/s en las rectas (la máxima del robot es 30)")
    p.add_argument("--sin-salida", action="store_true", help="no sale de la base: empieza donde está, en (0, 0)")
    p.add_argument("--sin-ventana", action="store_true")
    return p.parse_args()


ARGS = argumentos()


def ruta_borde(paredes, distancia):
    """Camino cerrado a `distancia` cm de todas las paredes, antihorario (paredes a la derecha), cada PASO_CM."""
    xs = [c for p in paredes for c in (p[0], p[2])]
    ys = [c for p in paredes for c in (p[1], p[3])]
    x0, y1 = min(xs) - 20, max(ys) + 20
    ancho, alto = int(max(xs) - x0 + 21), int(y1 - min(ys) + 21)
    a_px = lambda x, y: (int(round(x - x0)), int(round(y1 - y)))  # noqa: E731
    lienzo = np.full((alto, ancho), 255, np.uint8)
    for xa, ya, xb, yb in paredes:
        cv2.line(lienzo, a_px(xa, ya), a_px(xb, yb), 0, 2)
    for xa, ya, xb, yb in paredes:
        for punto in ((xa, ya), (xb, yb)):
            cv2.circle(lienzo, a_px(*punto), int(MARGEN_EXTRA_ESQUINAS_CM), 0, -1)
    _, etiquetas = cv2.connectedComponents((lienzo > 0).astype(np.uint8), connectivity=4)
    libre = (etiquetas == etiquetas[a_px(0, 0)[1], a_px(0, 0)[0]]).astype(np.uint8)
    dist = cv2.distanceTransform(libre, cv2.DIST_L2, 5)
    zona = (dist >= distancia + 1.0).astype(np.uint8)
    contornos, _ = cv2.findContours(zona, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    contorno = max(contornos, key=cv2.contourArea)[:, 0, :].astype(float)
    puntos = [(c + x0, y1 - f) for c, f in contorno]
    n = len(puntos)
    suaves = [(sum(puntos[(i + k) % n][0] for k in range(-3, 4)) / 7, sum(puntos[(i + k) % n][1] for k in range(-3, 4)) / 7)
              for i in range(n)]
    area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(suaves, suaves[1:] + suaves[:1]))
    if area < 0:
        suaves.reverse()
    ruta, resto = [suaves[0]], 0.0
    for a, b in zip(suaves, suaves[1:] + suaves[:1]):
        tramo = math.dist(a, b)
        while resto + tramo >= PASO_CM:
            t = (PASO_CM - resto) / tramo
            a = (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
            tramo = math.dist(a, b)
            ruta.append(a)
            resto = 0.0
        resto += tramo
    return ruta


def perfil_velocidad(ruta, vmax):
    """Velocidad máxima en cada punto: lenta donde el camino gira en los 40 cm siguientes, y con frenada posible."""
    n = len(ruta)
    rumbo = [math.atan2(ruta[(i + 1) % n][1] - ruta[i][1], ruta[(i + 1) % n][0] - ruta[i][0]) for i in range(n)]
    v = []
    for i in range(n):
        giro = max(abs(math.degrees(normalizar_angulo_rad(rumbo[(i + k) % n] - rumbo[i]))) for k in range(1, 20))
        v.append(VELOCIDAD_LENTA if giro > 25.0 else vmax)
    for _ in range(2):
        for i in range(n - 1, -1, -1):
            v[i] = min(v[i], math.sqrt(v[(i + 1) % n] ** 2 + 2 * FRENADA_CM_S2 * PASO_CM))
    return v


def normalizar_angulo_rad(a):
    return (a + math.pi) % (2 * math.pi) - math.pi


def rayo(paredes, x, y, angulo_grados, maximo=80.0):
    """Distancia desde (x, y) hasta la primera pared en esa dirección (o maximo)."""
    dx, dy = math.cos(math.radians(angulo_grados)), math.sin(math.radians(angulo_grados))
    mejor = maximo
    for xa, ya, xb, yb in paredes:
        ex, ey = xb - xa, yb - ya
        den = dx * ey - dy * ex
        if abs(den) < 1e-9:
            continue
        t = ((xa - x) * ey - (ya - y) * ex) / den
        u = ((xa - x) * dy - (ya - y) * dx) / den
        if 0.0 < t < mejor and -0.01 <= u <= 1.01:
            mejor = t
    return mejor


def correccion_ir(paredes, pose, ir):
    """Desplazamiento (dx, dy) de la pose según el IR de la derecha (-75°) y el de delante, comparando con el plano."""
    dx = dy = 0.0
    for indice, angulo, ganancia in ((0, -75, 0.7), (1, -50, 0.4), (3, 0, 0.4)):
        medido = ir[indice]
        if medido > 20.0:
            continue
        sx = pose.x + 17 * math.cos(math.radians(pose.theta + angulo))
        sy = pose.y + 17 * math.sin(math.radians(pose.theta + angulo))
        abanico = [rayo(paredes, sx, sy, pose.theta + angulo + d, 60.0) for d in (-12, 0, 12)]
        if max(abanico) - min(abanico) > 5.0:
            continue
        esperado = abanico[1]
        error = esperado - medido
        if abs(error) > 15.0:
            continue
        r = math.radians(pose.theta + angulo)
        dx += ganancia * error * math.cos(r)
        dy += ganancia * error * math.sin(r)
    return dx, dy


def guardar(nombre, muestras, choques, ruta):
    CARPETA.mkdir(parents=True, exist_ok=True)
    (CARPETA / nombre).write_text(json.dumps({
        "fecha": time.strftime("%Y-%m-%d %H:%M"), "margen_cm": ARGS.margen, "velocidad_max": ARGS.velocidad,
        "campos": ["t", "x", "y", "theta", "v", "w", "ir -75", "-50", "-25", "0", "25", "50", "75"],
        "muestras": muestras, "choques": choques, "ruta": [[round(x, 1), round(y, 1)] for x, y in ruta]}),
        encoding="utf-8")


async def prueba(robot):
    museo = json.loads(config.FICHERO_MUSEO.read_text(encoding="utf-8"))
    bx, by = museo.get("base", [-36, 0])
    paredes = museo["paredes"] + [[bx, by - 18, bx + 12, by - 18], [bx + 12, by - 18, bx + 12, by + 18],
                                  [bx + 12, by + 18, bx, by + 18]]
    ruta = ruta_borde(paredes, config.RADIO_ROBOT_CM + ARGS.margen)
    velocidad = perfil_velocidad(ruta, ARGS.velocidad)
    n = len(ruta)
    print(f"Ruta a {ARGS.margen:.0f} cm de las paredes: {n * PASO_CM / 100:.1f} m, "
          f"{sum(v >= ARGS.velocidad - 0.1 for v in velocidad) * 100 // n} % a {ARGS.velocidad:.0f} cm/s.")
    vista = Vista(museo, "Ronda por el borde · en directo", [f"A {ARGS.margen:.0f} cm de las paredes"],
                  ventana=not ARGS.sin_ventana)
    print(f"Batería: {await robot.bateria()} % · en directo: {vista.url}")
    loc = Localizador()
    if not ARGS.sin_salida:
        print("Salgo de la base: 30 cm marcha atrás y media vuelta.")
        await robot.avanzar(-30)
        await robot.girar(180)
    inicio_pose = salida_de(museo)
    loc.fijar(await robot.leer_pose(), inicio_pose)
    i = min(range(n), key=lambda k: math.dist(ruta[k], (inicio_pose.x, inicio_pose.y)))
    hecho, lento_hasta, dibujo = 0, 0.0, None
    anterior, v_ant, w_ant = None, 0.0, 0.0
    camino, muestras, choques = [], [], []
    nombre = f"ronda_{time.strftime('%Y%m%d_%H%M%S')}.json"
    inicio = guardado = robot.ahora()
    robot.limpiar_eventos()
    try:
        while hecho < n and not robot.levantado:
            ahora = robot.ahora()
            odo, ir = await asyncio.gather(robot.leer_pose(), robot.leer_ir())
            pose = loc.a_mapa(odo)
            dx, dy = correccion_ir(paredes, pose, ir)
            if dx or dy:
                pose = Pose(pose.x + dx, pose.y + dy, pose.theta)
                loc.fijar(odo, pose)
            retraso = min(0.4, ahora - anterior) if anterior else 0.0
            anterior = ahora
            futuro = Pose(pose.x + v_ant * retraso * math.cos(math.radians(pose.theta)),
                          pose.y + v_ant * retraso * math.sin(math.radians(pose.theta)), pose.theta + w_ant * retraso)
            while hecho < n and math.dist(ruta[(i + 1) % n], (pose.x, pose.y)) <= math.dist(ruta[i], (pose.x, pose.y)):
                i, hecho = (i + 1) % n, hecho + 1
            delante = min(ir[3], ir[2] * 0.85, ir[4] * 0.85)
            if robot.choque or delante < max(3.0, ARGS.margen - 2.0):
                choques.append([round(pose.x, 1), round(pose.y, 1), round(pose.theta, 1)])
                print(f"{'Choque' if robot.choque else 'Algo delante'} en ({pose.x:.0f}, {pose.y:.0f}): "
                      "paro, retrocedo y sigo despacio.")
                await robot.parar()
                await robot.avanzar(-3)
                v_ant = w_ant = 0.0
                robot.limpiar_eventos()
                lento_hasta = robot.ahora() + 3.0
                continue
            v_max = VELOCIDAD_LENTA if ahora < lento_hasta else velocidad[i]
            if math.dist(ruta[i], (pose.x, pose.y)) > 3.0:
                v_max = min(v_max, 15.0)
            mirar = max(20.0, 1.0 * v_max)
            j, recorrido = i, 0.0
            while recorrido < mirar:
                recorrido += math.dist(ruta[j], ruta[(j + 1) % n])
                j = (j + 1) % n
            alfa = normalizar_angulo(math.degrees(math.atan2(ruta[j][1] - futuro.y, ruta[j][0] - futuro.x)) -
                                     futuro.theta)
            if abs(alfa) > 50.0:
                v, w = 0.0, math.copysign(90.0, alfa)
            else:
                v = v_max
                w = math.degrees(2 * v * math.sin(math.radians(alfa)) / mirar)
            cerca_der = min(ir[0], ir[1] * 0.8, ir[2] * 0.7)
            cerca_izq = min(ir[6], ir[5] * 0.8, ir[4] * 0.7)
            umbral = ARGS.margen - 1.0
            if cerca_der < umbral or cerca_izq < umbral:
                w += 12.0 * max(0.0, umbral - cerca_der) - 12.0 * max(0.0, umbral - cerca_izq)
                w = max(-90.0, min(90.0, w))
                v = min(v, 8.0)
            v_ant, w_ant = v, w
            await robot.velocidades(v, w)
            camino.append((pose.x, pose.y))
            muestras.append([round(ahora - inicio, 2), round(pose.x, 1), round(pose.y, 1), round(pose.theta, 1),
                             round(v, 1), round(w, 1)] + [round(min(d, 999.0), 1) for d in ir])
            if dibujo is None or dibujo.done():
                dibujo = asyncio.ensure_future(vista.actualizar(ahora, camino=camino[::3], ruta=ruta[::5],
                                                                robot=(pose.x, pose.y, pose.theta)))
            vista.tecla()
            if ahora - guardado > 20.0:
                guardado = ahora
                guardar("ronda_en_curso.json", muestras, choques, ruta)
            await robot.esperar(0.02)
        print("Vuelta completa." if hecho >= n else "Me han levantado: paro.")
    finally:
        await robot.parar()
        guardar(nombre, muestras, choques, ruta)
        if dibujo is not None:
            await dibujo
        await vista.actualizar(robot.ahora(), forzar=True, camino=camino, ruta=ruta[::5])
        periodo = (muestras[-1][0] / max(1, len(muestras) - 1)) if muestras else 0.0
        print(f"Ronda: {hecho * PASO_CM / 100:.1f} m en {robot.ahora() - inicio:.0f} s · {len(choques)} paradas · "
              f"bucle cada {periodo:.2f} s · datos en {CARPETA / nombre}")
        vista.cerrar()


if __name__ == "__main__":
    modo_sin_portatil()
    config.DECELERACION_MAX_CM_S2 = 200.0
    config.ACELERACION_MAX_CM_S2 = 40.0
    con_robot(prueba)
