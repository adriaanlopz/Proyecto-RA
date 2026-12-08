"""Recupera los datos de una vuelta de P15 a partir de su imagen final (cuando la vuelta no guardó los datos).

Vuelve a dibujar el mismo plano para saber dónde cae cada centímetro en la imagen, y lee los colores:
azul = camino del robot (odometría), rojo = puntos de pared vistos por los IR. Saca las paredes con el camino:
cada tramo recto del camino tiene la pared a RADIO+holgura por el lado donde están los puntos rojos.

    python -m field_tests.mapeos.digitalizar_imagen field_tests/mapeos/bordes_3cm_2026-11-24.png --distancia 3
"""
import argparse
import json
import math
from pathlib import Path

import cv2
import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

import config  # noqa: E402
from field_tests import plano_circuito  # noqa: E402
from field_tests.mapa_bordes import cerrar_esquinas, juntar  # noqa: E402


def transformacion(museo, titulo):
    """Ejes del dibujo original: función píxel (columna, fila) → cm."""
    capturada = {}
    cerrar = plt.close
    plano_circuito.plt.close = lambda fig: capturada.setdefault("fig", fig)
    try:
        plano_circuito.dibujar(museo, Path(config.DATOS) / "recorridos" / "_calibrar.png", titulo=titulo)
    finally:
        plano_circuito.plt.close = cerrar
    fig = capturada["fig"]
    ancho, alto = fig.canvas.get_width_height()
    inversa = fig.axes[0].transData.inverted()
    directa = fig.axes[0].transData
    plt.close(fig)
    return (lambda c, f: inversa.transform((c, alto - f))), (lambda x, y: directa.transform((x, y))), (ancho, alto)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("imagen")
    p.add_argument("--distancia", type=float, default=3.0, help="cm a los que iba de la pared")
    p.add_argument("--titulo", default="Siguiendo los bordes · en directo")
    args = p.parse_args()
    museo = json.loads(config.FICHERO_MUSEO.read_text(encoding="utf-8"))
    a_cm, a_px, tam = transformacion(museo, args.titulo)
    img = cv2.imread(args.imagen)[:, :, ::-1].astype(int)
    assert (img.shape[1], img.shape[0]) == tam, f"tamaño distinto: {img.shape} frente a {tam}"
    c, f = a_px(-45, 60)
    print("comprobación, color de la pared izquierda:", img[int(round(tam[1] - f)), int(round(c))])
    r, g, b = img[:, :, 0], img[:, :, 1], img[:, :, 2]
    fuera = np.zeros(r.shape, bool)
    (c0, f0), (c1, f1) = a_px(-75, 133), a_px(25, 98)
    fuera[int(tam[1] - f0):int(tam[1] - f1), int(c0):int(c1)] = True           # leyenda
    (c0, f0), (c1, f1) = a_px(195, 54), a_px(340, 40)
    fuera[int(tam[1] - f0):int(tam[1] - f1), int(c0):int(c1)] = True           # texto de la caja
    azul = (r < 75) & (g >= 85) & (g <= 120) & (b >= 200) & ~fuera
    rojo = (r >= 200) & (r - g >= 50) & (r - b >= 50) & ~fuera
    filas, cols = np.nonzero(azul)
    camino = sorted({tuple(int(round(v)) for v in a_cm(cc, ff)) for ff, cc in zip(filas, cols)})
    n, _, _, centros = cv2.connectedComponentsWithStats(rojo.astype(np.uint8), connectivity=8)
    puntos = [tuple(round(v, 1) for v in a_cm(cx, cy)) for cx, cy in centros[1:]]
    print(f"camino: {len(camino)} celdas de 1 cm · puntos IR: {len(puntos)}")

    segmentos = cv2.HoughLinesP(azul.astype(np.uint8) * 255, 1, np.pi / 180, 25, minLineLength=40, maxLineGap=8)
    tramos = []
    for c0, f0, c1, f1 in segmentos.reshape(-1, 4):
        (xa, ya), (xb, yb) = a_cm(c0, f0), a_cm(c1, f1)
        ang = abs(math.degrees(math.atan2(yb - ya, xb - xa))) % 180
        if min(ang, 180 - ang) <= 12:
            tramos.append(["h", (ya + yb) / 2, min(xa, xb), max(xa, xb)])
        elif abs(ang - 90) <= 12:
            tramos.append(["v", (xa + xb) / 2, min(ya, yb), max(ya, yb)])
    tramos = juntar(tramos)
    holgura = config.RADIO_ROBOT_CM + args.distancia - 1.0
    pts = np.array(puntos)
    rectas = []
    for t in tramos:
        eje, pos, a, b = t
        largo, otro = (pts[:, 0], pts[:, 1]) if eje == "h" else (pts[:, 1], pts[:, 0])
        dentro = (largo >= a) & (largo <= b)
        mas = np.sum(dentro & (otro - pos >= 8) & (otro - pos <= 35))
        menos = np.sum(dentro & (pos - otro >= 8) & (pos - otro <= 35))
        if max(mas, menos) < 3 or b - a < 15:
            continue
        lado = 1 if mas >= menos else -1
        rectas.append([eje, pos + lado * holgura, a, b])
        print(f"  tramo {eje} en {pos:6.1f} de {a:6.1f} a {b:6.1f} · puntos IR {mas}/{menos} → pared en "
              f"{pos + lado * holgura:6.1f}")
    rectas = juntar(rectas)
    import field_tests.mapa_bordes as mb
    mb.ESQUINA_CM = 28.0
    rectas = cerrar_esquinas(rectas)
    paredes = mb.a_paredes(rectas, minimo=12.0)
    salida = Path(args.imagen).with_suffix(".json")
    salida.write_text(json.dumps({
        "origen": f"Digitalizado de {Path(args.imagen).name} (vuelta real de P15 del 24/11/2026 a {args.distancia:.0f} cm de "
                  "la pared, 21 m en 679 s, 78 roces; una persona sujetó las paredes). La vuelta no guardó los datos: el "
                  "camino y los puntos salen de los colores de la imagen, con unos 0,5 cm por píxel.",
        "distancia_cm": args.distancia, "camino_celdas_cm": camino, "puntos_ir": puntos,
        "tramos_rectos_del_camino": [[t[0], round(t[1], 1), round(t[2], 1), round(t[3], 1)] for t in tramos],
        "paredes": paredes}, ensure_ascii=False), encoding="utf-8")
    print(f"{len(paredes)} paredes · datos en {salida}")
    for s in paredes:
        print("  ", s)


if __name__ == "__main__":
    main()
