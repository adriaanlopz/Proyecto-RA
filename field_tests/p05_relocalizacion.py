"""P05 · Relocalización (sin robot): pose del robot calculada con una marca de posición conocida.

Coloca el robot quieto delante de una marca, mide con cinta dónde está la marca (x, y y hacia dónde mira) y
dónde está el robot. El programa hace 10 lecturas y da la pose del robot: compárala con la medida.

    python -m field_tests.p05_relocalizacion --marca 1 --x 120 --y 200 --theta -90
"""
import argparse
import asyncio
import statistics

import config
from field_tests.comun import preparar_consola
from nucleo.geometria import pose_desde_marca
from vision.percepcion import PercepcionCamara


async def principal(args):
    percepcion = PercepcionCamara(int(args.camara) if args.camara.isdigit() else args.camara)
    xs, ys, thetas = [], [], []
    try:
        for i in range(10):
            observacion = await percepcion.observar(quieto=False)
            marca = next((m for m in observacion.marcas if m.id == args.marca), None)
            if marca is None:
                print(f"Lectura {i + 1}: no veo la marca {args.marca}")
                continue
            pose = pose_desde_marca(marca, args.x, args.y, args.theta, config.CAMARA_A_CENTRO_CM)
            xs.append(pose.x)
            ys.append(pose.y)
            thetas.append(pose.theta)
            print(f"Lectura {i + 1}: marca a {marca.distancia:.1f} cm · robot en x = {pose.x:.1f}, y = {pose.y:.1f}, "
                  f"rumbo = {pose.theta:.1f}°")
            await asyncio.sleep(0.3)
    finally:
        percepcion.cerrar()
    if xs:
        print(f"\nMediana: x = {statistics.median(xs):.1f} cm, y = {statistics.median(ys):.1f} cm, "
              f"rumbo = {statistics.median(thetas):.1f}° · compárala con la cinta.")


if __name__ == "__main__":
    preparar_consola()
    p = argparse.ArgumentParser()
    p.add_argument("--marca", type=int, required=True)
    p.add_argument("--x", type=float, required=True)
    p.add_argument("--y", type=float, required=True)
    p.add_argument("--theta", type=float, required=True, help="dirección hacia la que mira la marca (grados)")
    p.add_argument("--camara", default=str(config.CAMARA_FUENTE))
    asyncio.run(principal(p.parse_args()))
