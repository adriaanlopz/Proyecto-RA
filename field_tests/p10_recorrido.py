"""P10 · Recorrido por el circuito: sigue la ruta de prueba de museo.json y dibuja el camino real sobre el plano.

Se puede hacer sin el portátil encima: el portátil, enchufado, controla el robot por Bluetooth (unos 10 m). El robot
empieza en el punto de salida (una baldosa delante de la base, mirando a la sala). Si está acoplado, primero sale de
la base. Pasa por los puntos de la ruta, vuelve al punto de salida y se acopla.

    python -m field_tests.p10_recorrido
    python -m field_tests.p10_recorrido --sin-acoplar
    python -m field_tests.p10_recorrido --sin-portatil     el robot solo, más rápido y con menos margen
"""
import argparse
import csv
import json
import time

import config
from field_tests.comun import con_robot, modo_sin_portatil
from field_tests.plano_circuito import dibujar
from mapa.localizador import Localizador
from nucleo.tipos import Pose
from robot import piloto


def argumentos():
    p = argparse.ArgumentParser()
    p.add_argument("--sin-acoplar", action="store_true", help="al terminar no vuelve a la base")
    p.add_argument("--sin-portatil", action="store_true", help="robot solo: más rápido y con menos margen")
    return p.parse_args()


ARGS = argumentos()


async def prueba(robot):
    museo = json.loads(config.FICHERO_MUSEO.read_text(encoding="utf-8"))
    if not museo.get("ruta_prueba"):
        print("museo.json no tiene «ruta_prueba»: no hay recorrido que hacer.")
        return
    ruta = [tuple(p) for p in museo["ruta_prueba"]]
    print(f"Batería: {await robot.bateria()} %")
    if await robot.acoplado():
        print("Está en la base: salgo. El punto de salida será donde quede (aproximado).")
        await robot.desacoplar()
    localizador = Localizador()
    localizador.fijar(await robot.leer_pose(), Pose(0.0, 0.0, 0.0))
    camino = []
    leer_pose = robot.leer_pose

    async def leer_y_apuntar():
        pose = await leer_pose()
        mapa = localizador.a_mapa(pose)
        if not camino or abs(camino[-1][0] - mapa.x) + abs(camino[-1][1] - mapa.y) > 2.0:
            camino.append((round(mapa.x, 1), round(mapa.y, 1)))
        return pose

    robot.leer_pose = leer_y_apuntar
    inicio_total = robot.ahora()
    try:
        for n, (x, y) in enumerate(ruta, start=1):
            inicio = robot.ahora()
            resultado = await piloto.ir_a(robot, localizador, x, y)
            pose = localizador.a_mapa(await robot.leer_pose())
            print(f"Tramo {n} → ({x:.0f}, {y:.0f}): {resultado} en {robot.ahora() - inicio:.1f} s · "
                  f"llega a ({pose.x:.0f}, {pose.y:.0f})")
            if resultado != piloto.OK:
                print("Paro el recorrido aquí.")
                break
        else:
            print(f"Recorrido completo en {robot.ahora() - inicio_total:.0f} s.")
            if not ARGS.sin_acoplar:
                await piloto.orientar(robot, localizador, 180.0)
                print("Me acoplo a la base...")
                print("Acoplado." if await robot.acoplar() else "NO me he podido acoplar.")
    finally:
        robot.leer_pose = leer_pose
        carpeta = config.DATOS / "recorridos"
        carpeta.mkdir(parents=True, exist_ok=True)
        nombre = f"recorrido_{time.strftime('%H%M%S')}"
        with open(carpeta / f"{nombre}.csv", "w", newline="", encoding="utf-8") as f:
            escritor = csv.writer(f)
            escritor.writerow(["x", "y"])
            escritor.writerows(camino)
        print(f"Camino dibujado en {dibujar(museo, carpeta / f'{nombre}.png', camino, 'Recorrido real')}")


if __name__ == "__main__":
    if ARGS.sin_portatil:
        modo_sin_portatil()
    con_robot(prueba)
