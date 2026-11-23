"""P04 · Cámara (sin robot): marcas ArUco y objetos que ve la webcam, con su distancia y su rumbo.

Sirve para medir el alcance de las marcas, comprobar que YOLO reconoce las «obras» elegidas y ver el error de la
distancia a los objetos frente a la cinta métrica.

    python -m laboratorio.p04_camara                  ventana en directo (Q sale · S guarda la imagen)
    python -m laboratorio.p04_camara --captura 5      sin ventana: 5 fotos anotadas en datos/capturas y un resumen
    python -m laboratorio.p04_camara --camara 1       otra cámara
"""
import argparse
import time

import cv2

import config
from laboratorio.comun import preparar_consola
from vision import vision
from vision.detector import DetectorObjetos
from vision.geometria_camara import medir_objeto
from vision.overlay import AMBAR, Lienzo, caja_deteccion, marco_vigilancia


def analizar(imagen, calibracion, detector, cfg):
    """Imagen anotada y listas de marcas y objetos detectados."""
    alto, ancho = imagen.shape[:2]
    matriz, distorsion = (calibracion or vision.calibracion_aproximada(ancho, alto)).para(ancho, alto)
    fx, fy, cx, cy = matriz[0, 0], matriz[1, 1], matriz[0, 2], matriz[1, 2]
    marcas = vision.detectar_marcas(imagen, matriz, distorsion, config.LADO_MARCA_CM)
    salida = imagen.copy()
    if marcas:
        cv2.aruco.drawDetectedMarkers(salida, [m.esquinas for m in marcas])
    lienzo = Lienzo(salida)
    for m in marcas:
        x, y = (int(v) for v in m.esquinas.reshape(4, 2)[0])
        lienzo.texto(f"marca {m.id} · {m.distancia:.0f} cm · {m.rumbo:+.0f}°", x, max(35, y - 24), 13,
                     (0, 0, 0), fondo=(120, 230, 120), negrita=True)
    objetos = []
    for clase, confianza, caja in detector.detectar(imagen):
        rumbo, dist = medir_objeto(caja, clase, cx, cy, fx, fy, config.CAMARA_ALTURA_CM,
                                   config.CAMARA_INCLINACION_GRADOS)
        objetos.append((clase, confianza, dist, rumbo))
        distancia = f" · {dist:.0f} cm" if dist else ""
        caja_deteccion(lienzo, caja, f"{clase} {confianza:.2f}{distancia}", AMBAR)
    marco_vigilancia(lienzo, "P04 · Prueba de cámara")
    return lienzo.terminar(), marcas, objetos


def capturar(args, camara, calibracion, detector, cfg):
    carpeta = config.DATOS / "capturas"
    carpeta.mkdir(parents=True, exist_ok=True)
    numero = 0
    for i in range(args.captura):
        imagen, numero = camara.esperar_imagen(10.0, numero)
        if imagen is None:
            print("No llega imagen de la cámara.")
            return
        salida, marcas, objetos = analizar(imagen, calibracion, detector, cfg)
        ruta = carpeta / f"captura_{time.strftime('%H%M%S')}_{i + 1}.png"
        vision.guardar_imagen(ruta, salida)
        textos = [f"marca {m.id} a {m.distancia:.0f} cm" for m in marcas]
        textos += [f"{c} ({p:.2f}, {d:.0f} cm)" if d else f"{c} ({p:.2f})" for c, p, d, _ in objetos]
        print(f"Foto {i + 1}: {', '.join(textos) if textos else 'nada detectado'} · {ruta.name}")
        time.sleep(args.intervalo)


def en_directo(camara, calibracion, detector, cfg):
    carpeta = config.DATOS / "capturas"
    numero = 0
    while True:
        imagen, numero = camara.esperar_imagen(5.0, numero)
        if imagen is None:
            print("No llega imagen de la cámara.")
            break
        salida, _, _ = analizar(imagen, calibracion, detector, cfg)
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


def main():
    preparar_consola()
    p = argparse.ArgumentParser()
    p.add_argument("--camara", default=str(config.CAMARA_FUENTE))
    p.add_argument("--captura", type=int, default=0, help="número de fotos sin ventana (0 = ventana en directo)")
    p.add_argument("--intervalo", type=float, default=1.5, help="segundos entre fotos en modo captura")
    p.add_argument("--confianza", type=float, default=0.3, help="confianza mínima de YOLO para mostrar un objeto")
    args = p.parse_args()
    cfg = vision.cargar_config()
    calibracion = vision.cargar_calibracion(vision.CARPETA / cfg["calibracion"])
    if calibracion is None:
        print("Sin calibración: se usa una aproximada (distancias orientativas). Calibra con: python vision/calibrar_camara.py 0")
    detector = DetectorObjetos(confianza=args.confianza)
    with vision.CamaraMovil(args.camara) as camara:
        if args.captura:
            capturar(args, camara, calibracion, detector, cfg)
        else:
            en_directo(camara, calibracion, detector, cfg)


if __name__ == "__main__":
    main()
