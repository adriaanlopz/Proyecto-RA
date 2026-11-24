"""P11 · Mapa con los IR: el robot rebota por el circuito como una Roomba y apunta dónde ve paredes. Sin medir a mano.

Va recto; cuando ve algo delante, se para y gira un ángulo al azar hacia el lado más libre. Así no se queda atrapado
(seguir una pared da vueltas sin fin alrededor de un obstáculo suelto) y, con el tiempo, pasa junto a todas las paredes.
Con la odometría, cada lectura fiable de los IR es un punto de pared en el plano. Al terminar dibuja los puntos sobre
museo.json para corregirlo. Mejor sin el portátil encima.

    python -m laboratorio.p11_mapa_ir                  3 minutos
    python -m laboratorio.p11_mapa_ir --segundos 300
"""
import argparse
import asyncio
import csv
import json
import math
import random
import time

import cv2

import config
from laboratorio.comun import con_robot, modo_sin_portatil
from laboratorio.en_directo import servir_imagen
from laboratorio.plano_circuito import dibujar
from mapa.localizador import Localizador
from nucleo.tipos import Pose
from robot.base import ANGULOS_IR
from robot.piloto import lado_libre

VELOCIDAD_CM_S = 10.0
ALCANCE_FIABLE_CM = 25.0
"""Más allá, las lecturas de los IR son ruido (sobre todo con sol): se toman como «no hay nada»."""
DISTANCIA_GIRO_CM = 22.0


def argumentos():
    p = argparse.ArgumentParser()
    p.add_argument("--segundos", type=float, default=180.0)
    p.add_argument("--con-portatil", action="store_true", help="con el portátil encima: más despacio y más margen")
    p.add_argument("--sin-ventana", action="store_true", help="no abre la ventana del mapa en directo")
    return p.parse_args()


ARGS = argumentos()


def guardar(museo, nombre, camino, puntos):
    carpeta = config.DATOS / "recorridos"
    carpeta.mkdir(parents=True, exist_ok=True)
    with open(carpeta / f"{nombre}.csv", "w", newline="", encoding="utf-8") as f:
        escritor = csv.writer(f)
        escritor.writerow(["tipo", "x", "y"])
        escritor.writerows([("camino", x, y) for x, y in camino] + [("pared", x, y) for x, y in puntos])
    return dibujar(museo, carpeta / f"{nombre}.png", camino, "Mapa con los IR", puntos)


async def prueba(robot):
    museo = json.loads(config.FICHERO_MUSEO.read_text(encoding="utf-8"))
    azar = random.Random()
    print(f"Batería: {await robot.bateria()} %")
    if await robot.acoplado():
        print("Está en la base: salgo.")
        await robot.desacoplar()
    localizador = Localizador()
    localizador.fijar(await robot.leer_pose(), Pose(0.0, 0.0, 0.0))
    camino, puntos = [], []
    rebotes = 0
    nombre = f"mapa_ir_{time.strftime('%H%M%S')}"
    en_directo = config.DATOS / "recorridos" / "mapa_en_directo.png"
    en_directo.parent.mkdir(parents=True, exist_ok=True)
    dibujar(museo, en_directo, None, "Mapa con los IR · en directo")
    print(f"Mapa en directo para el equipo (misma wifi): {servir_imagen(en_directo)}")
    inicio = robot.ahora()
    ultimo_aviso = ultimo_dibujo = inicio
    robot.limpiar_eventos()
    try:
        while robot.ahora() - inicio < ARGS.segundos:
            if robot.levantado:
                print("Me han levantado: paro.")
                break
            if robot.ahora() - ultimo_dibujo >= 2.0:
                ultimo_dibujo = robot.ahora()
                await asyncio.to_thread(dibujar, museo, en_directo, list(camino), "Mapa con los IR · en directo",
                                        list(puntos))
                if not ARGS.sin_ventana:
                    cv2.imshow("Mapa en directo (robot vigilante)", cv2.imread(str(en_directo)))
            if not ARGS.sin_ventana:
                cv2.waitKey(1)
            if robot.ahora() - ultimo_aviso >= 30.0:
                ultimo_aviso = robot.ahora()
                guardar(museo, nombre, camino, puntos)
                print(f"{robot.ahora() - inicio:.0f} s · {rebotes} rebotes · {len(puntos)} puntos de pared (guardado)")
            pose = localizador.a_mapa(await robot.leer_pose())
            ir = [d if d <= ALCANCE_FIABLE_CM else math.inf for d in await robot.leer_ir()]
            if not camino or math.dist(camino[-1], (pose.x, pose.y)) > 2.0:
                camino.append((round(pose.x, 1), round(pose.y, 1)))
            for angulo, d in zip(ANGULOS_IR, ir):
                if not math.isinf(d):
                    rumbo = math.radians(pose.theta + angulo)
                    alcance = config.RADIO_ROBOT_CM + d
                    puntos.append((round(pose.x + alcance * math.cos(rumbo), 1),
                                   round(pose.y + alcance * math.sin(rumbo), 1)))
            delante = min(d for a, d in zip(ANGULOS_IR, ir) if abs(a) <= 25.0)
            if robot.choque or delante < DISTANCIA_GIRO_CM:
                await robot.parar()
                if robot.choque:
                    await robot.avanzar(-8)
                rebotes += 1
                await robot.girar(lado_libre(ir) * azar.uniform(100.0, 170.0))
                robot.limpiar_eventos()
                continue
            await robot.velocidades(VELOCIDAD_CM_S, 0.0)
            await robot.esperar(config.PERIODO_CONTROL_S)
    finally:
        await robot.parar()
        cv2.destroyAllWindows()
        print(f"{rebotes} rebotes · {len(puntos)} puntos de pared · {len(camino)} puntos de camino")
        print(f"Mapa dibujado en {guardar(museo, nombre, camino, puntos)}")


if __name__ == "__main__":
    if not ARGS.con_portatil:
        modo_sin_portatil()
    con_robot(prueba)
