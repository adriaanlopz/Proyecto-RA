"""P04 · Cámara (sin robot): ventana con las marcas y los objetos que ve, con su distancia y su rumbo.

Sirve para medir el alcance de las marcas, comprobar que YOLO reconoce las «obras» elegidas y ver el error de la
distancia a los objetos frente a la cinta métrica. Teclas: Q sale · S guarda la imagen en datos/capturas.

    python -m field_tests.p04_camara
    python -m field_tests.p04_camara --camara 1
"""
import argparse
import time

import cv2

import config
from field_tests.comun import preparar_consola
from vision import vision
from vision.detector import DetectorObjetos
from vision.geometria_camara import medir_objeto


def texto(imagen, linea, fila, color=(255, 255, 255)):
    y = 28 + 26 * fila
    cv2.putText(imagen, linea, (10, y), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 4, cv2.LINE_AA)
    cv2.putText(imagen, linea, (10, y), cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 1, cv2.LINE_AA)


def main():
    preparar_consola()
    p = argparse.ArgumentParser()
    p.add_argument("--camara", default=str(config.CAMARA_FUENTE))
    args = p.parse_args()
    cfg = vision.cargar_config()
    calibracion = vision.cargar_calibracion(vision.CARPETA / cfg["calibracion"])
    if calibracion is None:
        print("Sin calibración: se usa una aproximada. Calibra con: python vision/calibrar_camara.py")
    detector = DetectorObjetos(confianza=config.CONFIANZA_MINIMA)
    carpeta = config.DATOS / "capturas"
    with vision.CamaraMovil(args.camara) as camara:
        numero = 0
        while True:
            imagen, numero = camara.esperar_imagen(5.0, numero)
            if imagen is None:
                print("No llega imagen de la cámara.")
                break
            alto, ancho = imagen.shape[:2]
            matriz, distorsion = (calibracion or vision.calibracion_aproximada(ancho, alto)).para(ancho, alto)
            fx, fy, cx, cy = matriz[0, 0], matriz[1, 1], matriz[0, 2], matriz[1, 2]
            marcas = vision.detectar_marcas(imagen, matriz, distorsion, config.LADO_MARCA_CM)
            salida = vision.anotar(imagen, marcas, matriz, distorsion, config.LADO_MARCA_CM, cfg)
            fila = len(marcas)
            for clase, confianza, caja in detector.detectar(imagen):
                rumbo, dist = medir_objeto(caja, clase, cx, cy, fx, fy, config.CAMARA_ALTURA_CM,
                                           config.CAMARA_INCLINACION_GRADOS)
                x1, y1, x2, y2 = (int(v) for v in caja)
                cv2.rectangle(salida, (x1, y1), (x2, y2), (0, 0, 255), 2)
                distancia = f"{dist:.0f} cm" if dist else "?"
                texto(salida, f"{clase} ({confianza:.2f}): {distancia}, rumbo {rumbo:+.0f}°", fila, (120, 200, 255))
                fila += 1
            cv2.imshow("P04 camara (Q sale, S guarda)", vision.para_mostrar(salida))
            tecla = cv2.waitKey(1) & 0xFF
            if tecla == ord("q"):
                break
            if tecla == ord("s"):
                carpeta.mkdir(parents=True, exist_ok=True)
                ruta = carpeta / f"captura_{time.strftime('%H%M%S')}.png"
                vision.guardar_imagen(ruta, salida)
                print(f"Guardada {ruta}")
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
