"""P07 · Base de carga con el portátil encima: sale de la base, avanza un poco y vuelve a acoplarse.

Empieza con el robot acoplado. Repite 3 veces y apunta cuántas lo consigue.

    python -m laboratorio.p07_acoplar
"""
from laboratorio.comun import con_robot


async def prueba(robot):
    for intento in range(1, 4):
        print(f"Intento {intento}: salgo de la base")
        await robot.desacoplar()
        await robot.avanzar(30)
        await robot.girar(180)
        print("Vuelvo a acoplarme...")
        acoplado = await robot.acoplar()
        print(f"Intento {intento}: {'acoplado' if acoplado else 'NO se ha acoplado'}")
        if not acoplado:
            break
        await robot.esperar(2.0)


if __name__ == "__main__":
    con_robot(prueba)
