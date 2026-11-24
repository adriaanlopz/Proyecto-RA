"""P06 · Piloto: va a un punto esquivando obstáculos y vuelve al inicio.

Primero sin nada en medio; después con una caja en el camino. Debe rodearla o, si no hay hueco, pararse y
decir «bloqueado».

    python -m laboratorio.p06_piloto                 (150 cm hacia delante)
    python -m laboratorio.p06_piloto --x 200 --y 50
"""
import argparse

from laboratorio.comun import con_robot, modo_sin_portatil
from mapa.localizador import Localizador
from nucleo.tipos import Pose
from robot import piloto


def argumentos():
    p = argparse.ArgumentParser()
    p.add_argument("--x", type=float, default=150.0)
    p.add_argument("--y", type=float, default=0.0)
    p.add_argument("--sin-portatil", action="store_true", help="robot solo: más rápido y con menos margen")
    return p.parse_args()


ARGS = argumentos()


async def prueba(robot):
    localizador = Localizador()
    localizador.fijar(await robot.leer_pose(), Pose(0.0, 0.0, 0.0))
    for nombre, x, y in (("destino", ARGS.x, ARGS.y), ("inicio", 0.0, 0.0)):
        inicio = robot.ahora()
        resultado = await piloto.ir_a(robot, localizador, x, y)
        pose = localizador.a_mapa(await robot.leer_pose())
        print(f"Ir al {nombre} ({x:.0f}, {y:.0f}): {resultado} en {robot.ahora() - inicio:.1f} s · "
              f"llega a ({pose.x:.1f}, {pose.y:.1f}) según la odometría")
        if resultado != piloto.OK:
            break
    else:
        await piloto.orientar(robot, localizador, 0.0)
        pose = localizador.a_mapa(await robot.leer_pose())
        print(f"Vuelve a mirar como al empezar: rumbo {pose.theta:+.1f}°")


if __name__ == "__main__":
    if ARGS.sin_portatil:
        modo_sin_portatil()
    con_robot(prueba)
