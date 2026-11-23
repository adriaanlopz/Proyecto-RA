"""P07 · Base de carga con el portátil encima: se acopla, sale de la base, avanza un poco y vuelve a acoplarse.

Si no empieza en la base, primero intenta acoplarse desde donde está (como al volver de una ronda): la base tiene
que estar delante, a menos de 2 m. Después repite 3 veces salir y volver, y apunta cuántas lo consigue y cuánto
tarda.

    python -m laboratorio.p07_acoplar
    python -m laboratorio.p07_acoplar --intentos 1
"""
import argparse
import time

from laboratorio.comun import con_robot


def argumentos():
    p = argparse.ArgumentParser()
    p.add_argument("--intentos", type=int, default=3)
    return p.parse_args()


ARGS = argumentos()


async def acoplar_cronometrado(robot):
    inicio = time.monotonic()
    acoplado = await robot.acoplar()
    return acoplado, time.monotonic() - inicio


async def prueba(robot):
    print(f"Batería: {await robot.bateria()} %")
    if not await robot.acoplado():
        print("No está en la base: intento acoplarme desde aquí...")
        acoplado, segundos = await acoplar_cronometrado(robot)
        print(f"Desde lejos: {'ACOPLADO' if acoplado else 'NO se ha acoplado'} en {segundos:.0f} s")
        if not acoplado:
            print("Acércalo a la base, mirándola de frente, y repite.")
            return
    conseguidos = 0
    for intento in range(1, ARGS.intentos + 1):
        print(f"\nIntento {intento}: salgo de la base")
        await robot.desacoplar()
        await robot.avanzar(30)
        await robot.girar(180)
        print("Vuelvo a acoplarme...")
        acoplado, segundos = await acoplar_cronometrado(robot)
        conseguidos += acoplado
        print(f"Intento {intento}: {'ACOPLADO' if acoplado else 'NO se ha acoplado'} en {segundos:.0f} s")
        if not acoplado:
            break
        await robot.esperar(2.0)
    print(f"\nRESULTADO: {conseguidos} de {ARGS.intentos} acoplamientos.")


if __name__ == "__main__":
    con_robot(prueba)
