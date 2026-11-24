"""Saca el plano (paredes) de una vuelta de P15 siguiendo los bordes.

Usa el IR de la derecha (-75°) mientras sigue la pared: cada lectura corta es un punto de la pared. Los puntos, en
orden, forman una línea que se simplifica (Douglas-Peucker), cada tramo se ajusta a una recta, se endereza a
horizontal o vertical (el circuito es de paredes rectas), se juntan los tramos de la misma pared y se cierran las
esquinas. Las paredes de cajas salen con sus dos caras si el robot ha pasado por los dos lados.

    python -m laboratorio.mapa_bordes                 dibuja el plano nuevo (datos/recorridos/mapa_bordes.png)
    python -m laboratorio.mapa_bordes --guardar       además lo escribe en museo.json (copia del anterior en datos/)
    python -m laboratorio.mapa_bordes --datos datos/recorridos/bordes_20261124_1830.json
"""
import argparse
import json
import math
import time
from pathlib import Path

import config
from laboratorio.plano_circuito import dibujar

ANGULOS = (-75, -50, -25, 0, 25, 50, 75)
MAX_IR_CM = 15.0
TOLERANCIA_CM = 4.0
ENDEREZAR_GRADOS = 15.0
JUNTAR_CM = 6.0
ESQUINA_CM = 30.0


def puntos_pared(muestras):
    """Puntos de pared en orden de tiempo, del IR de la derecha, mientras sigue o rodea la pared."""
    puntos = []
    for m in muestras:
        _, x, y, theta, estado = m[:5]
        d = m[5]
        if estado in ("pared", "borde") and d <= MAX_IR_CM:
            r = math.radians(theta + ANGULOS[0])
            p = (x + (config.RADIO_ROBOT_CM + d) * math.cos(r), y + (config.RADIO_ROBOT_CM + d) * math.sin(r))
            if not puntos or math.dist(puntos[-1], p) >= 1.5:
                puntos.append(p)
    return puntos


def _distancia_a_recta(p, a, b):
    if a == b:
        return math.dist(p, a)
    return abs((b[0] - a[0]) * (a[1] - p[1]) - (a[0] - p[0]) * (b[1] - a[1])) / math.dist(a, b)


def douglas_peucker(puntos, i, j, cortes):
    peor, k = 0.0, None
    for m in range(i + 1, j):
        d = _distancia_a_recta(puntos[m], puntos[i], puntos[j])
        if d > peor:
            peor, k = d, m
    if k is not None and peor > TOLERANCIA_CM:
        douglas_peucker(puntos, i, k, cortes)
        cortes.append(k)
        douglas_peucker(puntos, k, j, cortes)


def tramos(puntos):
    """Divide la línea de puntos en tramos rectos: [(lista de puntos)]."""
    cortes = [0]
    paso = 400
    for inicio in range(0, len(puntos) - 1, paso):
        fin = min(inicio + paso, len(puntos) - 1)
        douglas_peucker(puntos, inicio, fin, cortes)
        cortes.append(fin)
    cortes = sorted(set(cortes))
    return [puntos[a:b + 1] for a, b in zip(cortes, cortes[1:])]


def ajustar(pts):
    """Recta de un tramo: ('h', y, x0, x1), ('v', x, y0, y1) o ('o', x0, y0, x1, y1) si es inclinada."""
    n = len(pts)
    mx, my = sum(p[0] for p in pts) / n, sum(p[1] for p in pts) / n
    sxx = sum((p[0] - mx) ** 2 for p in pts)
    syy = sum((p[1] - my) ** 2 for p in pts)
    sxy = sum((p[0] - mx) * (p[1] - my) for p in pts)
    angulo = math.degrees(0.5 * math.atan2(2 * sxy, sxx - syy))
    xs, ys = sorted(p[0] for p in pts), sorted(p[1] for p in pts)
    if abs(angulo) <= ENDEREZAR_GRADOS or abs(abs(angulo) - 180) <= ENDEREZAR_GRADOS:
        return ["h", ys[n // 2], xs[0], xs[-1]]
    if abs(abs(angulo) - 90) <= ENDEREZAR_GRADOS:
        return ["v", xs[n // 2], ys[0], ys[-1]]
    r = math.radians(angulo)
    proy = sorted((p[0] - mx) * math.cos(r) + (p[1] - my) * math.sin(r) for p in pts)
    return ["o", mx + proy[0] * math.cos(r), my + proy[0] * math.sin(r),
            mx + proy[-1] * math.cos(r), my + proy[-1] * math.sin(r)]


def juntar(rectas):
    """Junta las rectas horizontales (o verticales) de la misma pared."""
    cambiado = True
    while cambiado:
        cambiado = False
        for i, a in enumerate(rectas):
            for j in range(i + 1, len(rectas)):
                b = rectas[j]
                if a[0] == b[0] != "o" and abs(a[1] - b[1]) <= JUNTAR_CM and \
                        min(a[3], b[3]) - max(a[2], b[2]) >= -10.0:
                    la, lb = a[3] - a[2], b[3] - b[2]
                    pos = (a[1] * la + b[1] * lb) / max(la + lb, 1e-6)
                    rectas[i] = [a[0], pos, min(a[2], b[2]), max(a[3], b[3])]
                    del rectas[j]
                    cambiado = True
                    break
            if cambiado:
                break
    return rectas


def cerrar_esquinas(rectas):
    """Alarga una horizontal y una vertical hasta su cruce si sus extremos están cerca."""
    for h in (r for r in rectas if r[0] == "h"):
        for v in (r for r in rectas if r[0] == "v"):
            cx, cy = v[1], h[1]
            ih = 2 if abs(h[2] - cx) <= abs(h[3] - cx) else 3
            iv = 2 if abs(v[2] - cy) <= abs(v[3] - cy) else 3
            if abs(h[ih] - cx) <= ESQUINA_CM and abs(v[iv] - cy) <= ESQUINA_CM:
                h[ih], v[iv] = cx, cy
    return rectas


def a_paredes(rectas, minimo=10.0):
    paredes = []
    for r in rectas:
        if r[0] == "h":
            seg = [r[2], r[1], r[3], r[1]]
        elif r[0] == "v":
            seg = [r[1], r[2], r[1], r[3]]
        else:
            seg = r[1:]
        if math.dist(seg[:2], seg[2:]) >= minimo:
            paredes.append([round(c) for c in seg])
    return paredes


def plano(muestras):
    puntos = puntos_pared(muestras)
    rectas = [ajustar(t) for t in tramos(puntos) if len(t) >= 4 and math.dist(t[0], t[-1]) >= 8.0]
    return a_paredes(cerrar_esquinas(juntar(rectas))), puntos


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--datos", default=str(config.DATOS / "recorridos" / "bordes_ultimo.json"))
    p.add_argument("--guardar", action="store_true", help="escribe las paredes en museo.json")
    args = p.parse_args()
    datos = json.loads(Path(args.datos).read_text(encoding="utf-8"))
    paredes, puntos = plano(datos["muestras"])
    museo = json.loads(config.FICHERO_MUSEO.read_text(encoding="utf-8"))
    museo["paredes"] = paredes
    camino = [(m[1], m[2]) for m in datos["muestras"]]
    salida = config.DATOS / "recorridos" / "mapa_bordes.png"
    dibujar(museo, salida, camino=camino, puntos=puntos,
            titulo=f"Plano sacado de los bordes ({datos['fecha']}) · {len(paredes)} paredes")
    print(f"{len(puntos)} puntos de pared · {len(paredes)} paredes · dibujo en {salida}")
    for s in paredes:
        print("  ", s)
    if args.guardar:
        copia = config.DATOS / "recorridos" / f"museo_anterior_{time.strftime('%Y%m%d_%H%M')}.json"
        copia.write_text(config.FICHERO_MUSEO.read_text(encoding="utf-8"), encoding="utf-8")
        museo["estado_del_plano"] = (f"MEDIDO con P15 siguiendo los bordes ({datos['fecha']}): paredes sacadas de los "
                                     f"IR a {datos['distancia_cm']:.0f} cm de la pared, con odometría (puede derivar "
                                     f"unos cm al final de la vuelta).")
        config.FICHERO_MUSEO.write_text(json.dumps(museo, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"museo.json actualizado (copia del anterior en {copia}).")


if __name__ == "__main__":
    main()
