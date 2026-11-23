import argparse
import sys

import cv2

import vision

VENTANA = "Calibracion de la camara"


def calcular(cfg, carpeta):
    rutas = sorted(list(carpeta.glob("*.png")) + list(carpeta.glob("*.jpg")))
    try:
        cal, usadas = vision.calibrar_desde_fotos(rutas, cfg["esquinas_tablero"], cfg["lado_cuadro_tablero_mm"])
    except ValueError as e:
        print(e)
        return 1
    ruta = vision.CARPETA / cfg["calibracion"]
    vision.guardar_calibracion(cal, ruta)
    print(f"Calibración guardada en {ruta}")
    print(f"Fotos usadas: {usadas} de {len(rutas)} · resolución {cal.ancho}x{cal.alto}")
    print(f"Error de reproyección: {cal.error_rms:.3f} px ({'bueno' if cal.error_rms < 1 else 'alto: repite con fotos más nítidas y variadas'})")
    print(f"fx = {cal.matriz[0, 0]:.1f} · fy = {cal.matriz[1, 1]:.1f} · cx = {cal.matriz[0, 2]:.1f} · cy = {cal.matriz[1, 2]:.1f}")
    return 0


def capturar(cfg, fuente, carpeta):
    esquinas = tuple(cfg["esquinas_tablero"])
    n = len(list(carpeta.glob("*.png")))
    with vision.CamaraMovil(fuente) as camara:
        imagen, ultimo = camara.esperar_imagen(10)
        if imagen is None:
            print(f"No llega imagen de {fuente}. Revisa la app del móvil, la dirección y que estéis en la misma red.")
            return None
        print("ESPACIO guarda la foto (solo si se ve el tablero) · C calcula · Q sale sin calcular")
        while True:
            imagen, ultimo = camara.esperar_imagen(5, ultimo)
            if imagen is None:
                print("Se ha cortado el vídeo.")
                return None
            gris = cv2.cvtColor(imagen, cv2.COLOR_BGR2GRAY)
            puntos = vision.buscar_tablero(gris, esquinas)
            vista = imagen.copy()
            if puntos is not None:
                cv2.drawChessboardCorners(vista, esquinas, puntos, True)
            estado = "tablero detectado" if puntos is not None else "buscando el tablero"
            texto = f"Fotos: {n}  ({estado})   ESPACIO guarda   C calcula   Q sale"
            cv2.putText(vista, texto, (12, 36), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 0, 0), 5, cv2.LINE_AA)
            cv2.putText(vista, texto, (12, 36), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 255, 255), 2, cv2.LINE_AA)
            cv2.imshow(VENTANA, vision.para_mostrar(vista))
            tecla = cv2.waitKey(1) & 0xFF
            if tecla == ord(" ") and puntos is not None:
                n += 1
                vision.guardar_imagen(carpeta / f"foto_{n:02d}.png", imagen)
                print(f"Foto {n} guardada")
            elif tecla in (ord("c"), ord("C")):
                return True
            elif tecla in (ord("q"), ord("Q"), 27):
                return False


def capturar_auto(cfg, fuente, carpeta, objetivo, tiempo_max=240.0, ver=True):
    """Guarda sola una foto cada vez que ve el tablero en una posición distinta de la anterior.

    Con ver=True enseña la cámara con el tablero marcado y las fotos que lleva (Q cancela). El tiempo máximo empieza
    a contar cuando ve el tablero por primera vez.
    """
    import time
    import numpy as np
    esquinas = tuple(cfg["esquinas_tablero"])
    for vieja in carpeta.glob("*.png"):
        vieja.unlink()
    guardadas, ultimo_centro, ultimo_tamano, ultima_vez = 0, None, None, 0.0
    print(f"Mueve el tablero delante de la cámara: centro, esquinas, cerca, lejos e inclinado. Objetivo: {objetivo} fotos.")
    with vision.CamaraMovil(fuente) as camara:
        inicio = None
        imagen, ultimo = camara.esperar_imagen(10)
        if imagen is None:
            print(f"No llega imagen de la cámara {fuente}.")
            return False
        while guardadas < objetivo and (inicio is None or time.monotonic() - inicio < tiempo_max):
            imagen, ultimo = camara.esperar_imagen(5, ultimo)
            if imagen is None:
                print("Se ha cortado el vídeo.")
                return False
            puntos = vision.buscar_tablero(cv2.cvtColor(imagen, cv2.COLOR_BGR2GRAY), esquinas)
            if ver:
                vista = imagen.copy()
                if puntos is not None:
                    cv2.drawChessboardCorners(vista, esquinas, puntos, True)
                texto = f"Fotos: {guardadas}/{objetivo}  " + ("TABLERO VISTO" if puntos is not None else "buscando el tablero")
                cv2.putText(vista, texto, (12, 36), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 0, 0), 5, cv2.LINE_AA)
                cv2.putText(vista, texto, (12, 36), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 255, 0) if puntos is not None
                            else (0, 255, 255), 2, cv2.LINE_AA)
                cv2.imshow(VENTANA, vision.para_mostrar(vista))
                if cv2.waitKey(1) & 0xFF in (ord("q"), 27):
                    print("Cancelado.")
                    return False
            if puntos is not None and inicio is None:
                inicio = time.monotonic()
                print(f"Tablero visto: empiezan a contar {tiempo_max:.0f} s.")
            if puntos is None or time.monotonic() - ultima_vez < 1.2:
                continue
            centro = puntos.reshape(-1, 2).mean(axis=0)
            tamano = float(np.ptp(puntos.reshape(-1, 2)[:, 0]))
            parecida = ultimo_centro is not None and np.linalg.norm(centro - ultimo_centro) < 40 and \
                abs(tamano - ultimo_tamano) < 0.1 * ultimo_tamano
            if parecida:
                continue
            guardadas += 1
            vision.guardar_imagen(carpeta / f"foto_{guardadas:02d}.png", imagen)
            ultimo_centro, ultimo_tamano, ultima_vez = centro, tamano, time.monotonic()
            print(f"Foto {guardadas} de {objetivo} guardada (tablero en x = {centro[0]:.0f}, y = {centro[1]:.0f} px)")
    if guardadas < objetivo:
        print(f"Solo se han guardado {guardadas} fotos en {tiempo_max:.0f} s.")
    return guardadas >= 8


def main(argv=None):
    cfg = vision.cargar_config()
    p = argparse.ArgumentParser(description="Calibra la cámara del móvil con el tablero impreso.")
    p.add_argument("fuente", nargs="?", default=cfg["fuente"], help="URL del vídeo del móvil o número de webcam")
    p.add_argument("--solo-calcular", action="store_true", help="calcula con las fotos ya guardadas, sin abrir la cámara")
    p.add_argument("--auto", type=int, default=0, help="guarda sola N fotos del tablero y calcula")
    p.add_argument("--sin-ventana", action="store_true", help="con --auto, no enseña la cámara")
    p.add_argument("--cuadro-mm", type=float, default=None,
                   help="lado real de un cuadro (mm), por ejemplo medido en la pantalla del móvil")
    a = p.parse_args(argv)
    if a.cuadro_mm:
        cfg["lado_cuadro_tablero_mm"] = a.cuadro_mm
        print(f"Lado del cuadro: {a.cuadro_mm} mm")
    carpeta = vision.CARPETA / "fotos_calibracion"
    carpeta.mkdir(exist_ok=True)
    if a.auto:
        bien = capturar_auto(cfg, a.fuente, carpeta, a.auto, ver=not a.sin_ventana)
        cv2.destroyAllWindows()
        if not bien:
            return 1
    elif not a.solo_calcular:
        seguir = capturar(cfg, a.fuente, carpeta)
        cv2.destroyAllWindows()
        if not seguir:
            return 1 if seguir is None else 0
    return calcular(cfg, carpeta)


if __name__ == "__main__":
    sys.exit(main())
