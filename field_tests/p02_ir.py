"""P02 · Sensores IR: muestra las 7 distancias dos veces por segundo durante 30 s.

Pon una caja delante a 10, 20 y 30 cm (con cinta métrica) y compara. Así se comprueba que la calibración de la
Lab 02 sigue valiendo con el portátil encima.

    python -m field_tests.p02_ir
"""
from field_tests.comun import cm, con_robot
from robot.base import ANGULOS_IR


async def prueba(robot):
    print("  ".join(f"{a:+5.0f}°" for a in ANGULOS_IR))
    for _ in range(60):
        print("  ".join(cm(d) for d in await robot.leer_ir()))
        await robot.esperar(0.5)


if __name__ == "__main__":
    con_robot(prueba)
