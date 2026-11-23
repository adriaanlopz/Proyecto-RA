"""P03 · Odometría con el portátil encima: avanza 100 cm y gira una vuelta; tú lo mides con cinta.

Marca con cinta adhesiva la posición y la dirección iniciales. Compara lo que dice el robot con lo medido:
ese error es la deriva que corrigen las marcas.

    python -m field_tests.p03_odometria
    python -m field_tests.p03_odometria --distancia 150 --vueltas 2
"""
import argparse

from field_tests.comun import con_robot
from nucleo.geometria import normalizar_angulo


def argumentos():
    p = argparse.ArgumentParser()
    p.add_argument("--distancia", type=float, default=100.0)
    p.add_argument("--vueltas", type=int, default=1)
    return p.parse_args()


ARGS = argumentos()


async def prueba(robot):
    if await robot.acoplado():
        print("Está en la base: salgo primero.")
        await robot.desacoplar()
    inicio = await robot.leer_pose()
    await robot.avanzar(ARGS.distancia)
    await robot.esperar(0.5)
    fin = await robot.leer_pose()
    recorrido = ((fin.x - inicio.x) ** 2 + (fin.y - inicio.y) ** 2) ** 0.5
    print(f"Avance pedido: {ARGS.distancia:.0f} cm · según la odometría: {recorrido:.1f} cm · mídelo con la cinta.")
    antes = fin.theta
    for _ in range(ARGS.vueltas):
        await robot.girar(360)
    await robot.esperar(0.5)
    despues = (await robot.leer_pose()).theta
    print(f"Giro pedido: {360 * ARGS.vueltas}° · la odometría termina desviada "
          f"{normalizar_angulo(despues - antes):+.1f}° · compara con la marca de dirección del suelo.")


if __name__ == "__main__":
    con_robot(prueba)
