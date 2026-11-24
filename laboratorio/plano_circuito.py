"""Plano del circuito real (museo.json) sobre la cuadrícula de baldosas, con la ruta de prueba y el camino recorrido.

    python -m laboratorio.plano_circuito                          plano con la ruta de prueba
    python -m laboratorio.plano_circuito datos/recorridos/X.csv   y además el camino que hizo el robot
"""
import csv
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

import config

BALDOSA_CM = 60.0


def dibujar(museo, salida, camino=None, titulo="Circuito del laboratorio", puntos=None):
    x0 = min(min(p[0], p[2]) for p in museo["paredes"]) - 30
    x1 = max(max(p[0], p[2]) for p in museo["paredes"]) + 30
    y0 = min(min(p[1], p[3]) for p in museo["paredes"]) - 30
    y1 = max(max(p[1], p[3]) for p in museo["paredes"]) + 30
    fig, ax = plt.subplots(figsize=(9, 9 * (y1 - y0) / (x1 - x0) + 1), dpi=120)
    origen_x = museo["paredes"][0][0]
    origen_y = museo["paredes"][1][1]
    k = int((x0 - origen_x) // BALDOSA_CM) - 1
    while origen_x + k * BALDOSA_CM <= x1:
        ax.axvline(origen_x + k * BALDOSA_CM, color="#d9c7a7", lw=0.8, zorder=0)
        k += 1
    k = int((y0 - origen_y) // BALDOSA_CM) - 1
    while origen_y + k * BALDOSA_CM <= y1:
        ax.axhline(origen_y + k * BALDOSA_CM, color="#d9c7a7", lw=0.8, zorder=0)
        k += 1
    for i, sala in enumerate(museo.get("salas", [])):
        ax.add_patch(plt.Rectangle((sala["x0"], sala["y0"]), sala["x1"] - sala["x0"], sala["y1"] - sala["y0"],
                                   color=["#e8f1fb", "#eef8ec", "#fbf1e6"][i % 3], zorder=1))
        ax.text((sala["x0"] + sala["x1"]) / 2, sala["y0"] + 12, sala["nombre"], ha="center", fontsize=10,
                color="#445", zorder=5)
    for xa, ya, xb, yb in museo["paredes"]:
        ax.plot([xa, xb], [ya, yb], color="#8a5a2b", lw=4, solid_capstyle="round", zorder=3)
    if "base" in museo:
        bx, by = museo["base"]
        ax.add_patch(plt.Rectangle((bx, by - 15), 10, 30, color="#222", zorder=4))
        ax.text(bx + 14, by + 20, "base", ha="left", va="center", fontsize=9, zorder=5)
    for obstaculo in museo.get("obstaculos", []):
        ax.add_patch(plt.Circle((obstaculo["x"], obstaculo["y"]), obstaculo["radio"], color="#3b82f6", zorder=4))
        ax.text(obstaculo["x"], obstaculo["y"] + obstaculo["radio"] + 6, obstaculo["nombre"], ha="center", fontsize=8,
                color="#1d4ed8", zorder=5)
    ruta = museo.get("ruta_prueba")
    if ruta:
        xs, ys = zip(*([(0, 0)] + [tuple(p) for p in ruta]))
        ax.plot(xs, ys, "--", color="#999", lw=1.2, zorder=4, label="ruta pedida")
        for n, (x, y) in enumerate(ruta[:4], start=1):
            ax.scatter([x], [y], s=60, color="#f97316", zorder=6)
            ax.text(x + 6, y + 6, f"P{n}", fontsize=9, color="#c2410c", zorder=6)
    if puntos:
        px, py = zip(*puntos)
        ax.scatter(px, py, s=4, color="#dc2626", alpha=0.5, zorder=4, label="pared vista por los IR")
    if camino:
        cx, cy = zip(*camino)
        ax.plot(cx, cy, color="#2563eb", lw=2, zorder=5, label="camino del robot (odometría)")
    ax.scatter([0], [0], marker="^", s=120, color="#16a34a", zorder=7, label="salida (mirando a +x)")
    ax.set_xlim(x0, x1)
    ax.set_ylim(y0, y1)
    ax.set_aspect("equal")
    ax.set_xlabel("x (cm)")
    ax.set_ylabel("y (cm)")
    ax.set_title(f"{titulo} · cuadrícula = baldosas de 60 cm", fontsize=11)
    ax.legend(loc="upper left", fontsize=8, framealpha=0.9)
    fig.tight_layout()
    fig.savefig(salida)
    plt.close(fig)
    return salida


def leer_camino(ruta_csv):
    with open(ruta_csv, newline="", encoding="utf-8") as f:
        return [(float(fila["x"]), float(fila["y"])) for fila in csv.DictReader(f)]


def main():
    museo = json.loads(config.FICHERO_MUSEO.read_text(encoding="utf-8"))
    camino = leer_camino(sys.argv[1]) if len(sys.argv) > 1 else None
    carpeta = config.DATOS / "recorridos"
    carpeta.mkdir(parents=True, exist_ok=True)
    nombre = Path(sys.argv[1]).stem if camino else "plano_circuito"
    print(dibujar(museo, carpeta / f"{nombre}.png", camino))


if __name__ == "__main__":
    main()
