"""P18 · Ajustar la cámara montada en el soporte: calcula su inclinación con una caja a distancia conocida.

La calibración de la lente (vision/calibracion_camara.json) no cambia; con el soporte cambian la altura de la cámara
sobre el suelo y su inclinación. Con la altura medida con la regla y una caja en el suelo a una distancia conocida,
la inclinación sale de la fila de la imagen donde la caja toca el suelo:
    inclinación = atan(altura / distancia) - atan((fila - cy) / fy)

  1. Robot con el portátil montado, quieto. Delante, solo suelo y UNA caja, recta y centrada.
  2. Mide con la regla: altura de la webcam al suelo, y distancia en el suelo desde justo debajo de la webcam hasta
     la base de la cara de la caja que mira al robot.

    python -m laboratorio.p18_ajustar_camara --altura 45 --distancia 120
"""
import argparse
import math
import statistics

import cv2

import config
from vision import vision
from vision.percepcion import aprender_suelo, crear_detector_suelo


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--altura", type=float, required=True, help="cm de la webcam al suelo")
    p.add_argument("--distancia", type=float, required=True, help="cm en el suelo de la webcam a la caja")
    p.add_argument("--camara", default=str(config.CAMARA_FUENTE))
    p.add_argument("--fotos", type=int, default=8)
    p.add_argument("--inclinacion-aprox", type=float, default=25.0, help="solo para buscar la caja (grados)")
    args = p.parse_args()
    cfg = vision.cargar_config()
    calibracion = vision.cargar_calibracion(vision.CARPETA / cfg["calibracion"])
    suelo = crear_detector_suelo()
    filas = []
    with vision.CamaraMovil(args.camara) as camara:
        numero = 0
        print("Aprendiendo el color del suelo (deja libre la parte de abajo de la imagen)...")
        while len(filas) < args.fotos:
            imagen, numero = camara.esperar_imagen(5.0, numero)
            if imagen is None:
                print("No llega imagen de la cámara.")
                return
            alto, ancho = imagen.shape[:2]
            matriz, _ = (calibracion or vision.calibracion_aproximada(ancho, alto)).para(ancho, alto)
            fx, fy, cx, cy = matriz[0, 0], matriz[1, 1], matriz[0, 2], matriz[1, 2]
            if suelo.modelo.fotos < config.FOTOS_APRENDER_SUELO:
                aprender_suelo(suelo, imagen, [])
                continue
            bultos = suelo.detectar(imagen, fx, fy, cx, cy, args.altura, args.inclinacion_aprox)
            if not bultos:
                print("No veo la caja: ¿está delante y centrada?")
                continue
            caja = min(bultos, key=lambda b: abs((b.caja[0] + b.caja[2]) / 2 - cx)).caja
            filas.append(caja[3])
            print(f"  foto {len(filas)}: la caja toca el suelo en la fila {caja[3]} (de {alto})")
        fila = statistics.median(filas)
        inclinacion = math.degrees(math.atan2(args.altura, args.distancia)) - math.degrees(math.atan2(fila - cy, fy))
        print(f"\nAltura {args.altura:.1f} cm · inclinación hacia abajo {inclinacion:.1f}° "
              f"(fila {fila:.0f}, cy {cy:.0f}, fy {fy:.0f}).")
        ruta = config.DATOS / "capturas" / "ajuste_camara.png"
        ruta.parent.mkdir(parents=True, exist_ok=True)
        cv2.imwrite(str(ruta), imagen)
        print(f"Foto guardada en {ruta}. Pon en config.py: CAMARA_ALTURA_CM = {args.altura:.1f} y "
              f"CAMARA_INCLINACION_GRADOS = {inclinacion:.1f}")


if __name__ == "__main__":
    main()
