"""P02 · Sensores IR: comprueba con cinta métrica que la calibración de la Lab 02 sigue valiendo con el portátil encima.

Guiada: pide poner una caja delante del robot a cada distancia, espera unos segundos, mide el sensor central
varias veces y al final compara con la cinta. También guarda la lectura sin convertir, por si hay que recalibrar.

    python -m field_tests.p02_ir                       a 10, 20 y 30 cm
    python -m field_tests.p02_ir --distancias 5 10 15 20 25 30
    python -m field_tests.p02_ir --libre               las 7 distancias dos veces por segundo durante 30 s
"""
import argparse
import math
import statistics

from field_tests.comun import cm, con_robot
from robot.base import ANGULOS_IR

CENTRAL = 3


async def libre(robot):
    print("  ".join(f"{a:+5.0f}°" for a in ANGULOS_IR))
    for _ in range(60):
        print("  ".join(cm(d) for d in await robot.leer_ir()))
        await robot.esperar(0.5)


def guiada(distancias, espera, lecturas):
    async def prueba(robot):
        resultados = []
        for real in distancias:
            print(f"\n▶ Pon la caja delante del robot, a {real:.0f} cm del frontal (sensor central). Mido en {espera:.0f} s...")
            await robot.esperar(espera)
            medidas, crudas, todas = [], [], []
            for _ in range(lecturas):
                ir = await robot.leer_ir()
                todas.append(ir)
                medidas.append(ir[CENTRAL])
                crudas.append((await robot.leer_ir_crudo())[CENTRAL])
                await robot.esperar(0.3)
            sensores = [statistics.median(t[i] for t in todas) for i in range(len(ANGULOS_IR))]
            print("  Los 7 sensores (derecha → izquierda): " +
                  "  ".join(f"{a:+.0f}°={cm(d).strip()}" for a, d in zip(ANGULOS_IR, sensores)))
            validas = [m for m in medidas if not math.isinf(m)]
            medida = statistics.median(validas) if validas else math.inf
            cruda = statistics.median(crudas)
            error = medida - real
            resultados.append((real, medida, cruda, error))
            print(f"  Mide {cm(medida)} cm (lectura sin convertir {cruda:.0f}) · error {error:+.1f} cm"
                  if validas else f"  No la ve (lectura sin convertir {cruda:.0f})")
        print("\nResumen del sensor central")
        print("  Real    Mide    Lectura   Error")
        for real, medida, cruda, error in resultados:
            print(f"  {real:4.0f}   {cm(medida)}   {cruda:7.0f}   {error:+5.1f}" if not math.isinf(medida)
                  else f"  {real:4.0f}   libre   {cruda:7.0f}       -")
        malos = [r for r in resultados if math.isinf(r[1]) or abs(r[3]) >= 3.0]
        if all(math.isinf(r[1]) and r[2] < 30 for r in resultados):
            print("\nRESULTADO: NO VE NADA. ¿Estaba la caja delante? Si estaba, algo tapa el frontal del robot "
                  "(la franja negra del parachoques) o la caja es negra o brillante.")
        else:
            print("\nRESULTADO: " + ("BIEN, error de menos de 3 cm en todas." if not malos else
                                     f"HAY QUE RECALIBRAR: {len(malos)} medida(s) con 3 cm o más de error."))
    return prueba


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--distancias", type=float, nargs="+", default=[10, 20, 30])
    p.add_argument("--espera", type=float, default=10.0, help="segundos para colocar la caja")
    p.add_argument("--lecturas", type=int, default=10)
    p.add_argument("--libre", action="store_true")
    a = p.parse_args()
    con_robot(libre if a.libre else guiada(a.distancias, a.espera, a.lecturas))
