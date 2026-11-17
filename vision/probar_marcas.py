import argparse
import sys
import time
from datetime import datetime

import cv2

import vision

VENTANA = "Marcas ArUco"


def main(argv=None):
    cfg = vision.cargar_config()
    p = argparse.ArgumentParser(description="Detecta las marcas ArUco en el vídeo del móvil y calcula la pose del robot.")
    p.add_argument("fuente", nargs="?", default=cfg["fuente"], help="URL del vídeo del móvil o número de webcam")
    a = p.parse_args(argv)
    calibracion = vision.cargar_calibracion(vision.CARPETA / cfg["calibracion"])
    mapa = vision.marcas_del_mapa(cfg)
    lado = cfg["lado_marca_cm"]
    with vision.CamaraMovil(a.fuente) as camara:
        imagen, ultimo = camara.esperar_imagen(10)
        if imagen is None:
            print(f"No llega imagen de {a.fuente}. Revisa la app del móvil, la dirección y que estéis en la misma red.")
            return 1
        if calibracion is None:
            print("Aviso: no hay calibración; se usa una aproximada y las distancias no son fiables. Ejecuta antes calibrar_camara.py.")
            calibracion = vision.calibracion_aproximada(imagen.shape[1], imagen.shape[0])
        print("S guarda una captura · Q sale")
        siguiente_informe = 0.0
        while True:
            imagen, ultimo = camara.esperar_imagen(5, ultimo)
            if imagen is None:
                print("Se ha cortado el vídeo.")
                break
            _, edad, _ = camara.ultima()
            matriz, distorsion = calibracion.para(imagen.shape[1], imagen.shape[0])
            marcas = vision.detectar_marcas(imagen, matriz, distorsion, lado)
            poses = {m.id: vision.pose_robot(m, mapa[m.id], cfg["camara_a_centro_cm"]) for m in marcas if m.id in mapa}
            vista = vision.anotar(imagen, marcas, matriz, distorsion, lado, cfg, poses, edad)
            if time.monotonic() >= siguiente_informe:
                siguiente_informe = time.monotonic() + 1.0
                for m in marcas:
                    linea = (f"{vision.nombre_marca(cfg, m.id)}: d = {m.distancia:.1f} cm · rumbo = {m.rumbo:+.1f}° · "
                             f"phi = {m.giro:+.1f}°")
                    if m.id in poses:
                        x, y, th = poses[m.id]
                        linea += f" · robot = ({x:.1f}, {y:.1f}, {th:.1f}°)"
                    print(linea)
            cv2.imshow(VENTANA, vision.para_mostrar(vista))
            tecla = cv2.waitKey(1) & 0xFF
            if tecla in (ord("s"), ord("S")):
                ruta = vision.CARPETA / f"captura_{datetime.now():%Y%m%d_%H%M%S}.png"
                vision.guardar_imagen(ruta, vista)
                print(f"Captura guardada en {ruta}")
            elif tecla in (ord("q"), ord("Q"), 27):
                break
    cv2.destroyAllWindows()
    return 0


if __name__ == "__main__":
    sys.exit(main())
