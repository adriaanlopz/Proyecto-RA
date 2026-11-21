"""Plano del museo en PNG para los avisos y el informe.

Dibuja las salas, las paredes, el mapa aprendido (nodos, aristas y marcas), las obras, el robot y, si se pide,
la ubicación de una alerta con una diana roja, la trayectoria de un intruso o el recorrido de una ronda.
"""
import io
import math

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import FancyBboxPatch, Rectangle  # noqa: E402

C = {
    "sala": "#F1F5F9", "borde_sala": "#CBD5E1", "pared": "#334155", "arista": "#93C5FD", "nodo": "#1D4ED8",
    "marca": "#EAB308", "obra": "#16A34A", "robot": "#F59E0B", "alerta": "#DC2626", "recorrido": "#60A5FA",
    "texto": "#0F172A", "suave": "#64748B",
}


def _limites(gemelo):
    xs, ys = [], []
    for s in gemelo.salas:
        xs += [s["x0"], s["x1"]]
        ys += [s["y0"], s["y1"]]
    for n in gemelo.grafo.nodos.values():
        xs.append(n.x)
        ys.append(n.y)
    if not xs:
        return -100, 100, -100, 100
    return min(xs) - 30, max(xs) + 30, min(ys) - 30, max(ys) + 30


def _suavizar(puntos, ventana=7):
    """Media móvil de la trayectoria, para quitar el ruido de la medida al dibujarla."""
    if len(puntos) <= ventana:
        return list(puntos)
    medio = ventana // 2
    suaves = []
    for i in range(len(puntos)):
        tramo = puntos[max(0, i - medio):i + medio + 1]
        suaves.append((sum(p[0] for p in tramo) / len(tramo), sum(p[1] for p in tramo) / len(tramo)))
    return [puntos[0]] + suaves[1:-1] + [puntos[-1]]


def _diana(ax, x, y, etiqueta=None):
    for radio, alfa in ((42, 0.12), (28, 0.22), (16, 0.9)):
        ax.add_patch(plt.Circle((x, y), radio, color=C["alerta"], alpha=alfa, zorder=8, linewidth=0))
    ax.add_patch(plt.Circle((x, y), 5, color="white", zorder=9))
    if etiqueta:
        ax.annotate(etiqueta, (x, y), xytext=(0, 34), textcoords="offset points", ha="center", fontsize=9,
                    fontweight="bold", color="white", zorder=10,
                    bbox=dict(boxstyle="round,pad=0.35", fc=C["alerta"], ec="none"),
                    arrowprops=dict(arrowstyle="-", color=C["alerta"], lw=1.5))


def dibujar_plano(gemelo, marcar=None, titulo=None, subtitulo=None, etiqueta=None, trayectoria=None,
                  ronda_recorrido=None, numerar_anomalias=None):
    """PNG (bytes) del plano.

    marcar: (x, y) de la alerta. etiqueta: texto del bocadillo de la alerta. trayectoria: [(x, y), ...] de un
    intruso. ronda_recorrido: número de ronda cuyo recorrido se dibuja. numerar_anomalias: lista de anomalías
    que se marcan con su identificador (para el informe).
    """
    x0, x1, y0, y1 = _limites(gemelo)
    ancho = 7.5
    fig, ax = plt.subplots(figsize=(ancho, max(3.5, ancho * (y1 - y0) / (x1 - x0) + 1.0)), dpi=130)
    fig.patch.set_facecolor("white")

    for sala in gemelo.salas:
        ax.add_patch(Rectangle((sala["x0"], sala["y0"]), sala["x1"] - sala["x0"], sala["y1"] - sala["y0"],
                               facecolor=C["sala"], edgecolor=C["borde_sala"], linewidth=1, zorder=0))
        ax.text(sala["x1"] - 12, sala["y0"] + 12, sala["nombre"], ha="right", va="bottom", fontsize=10,
                fontweight="bold", color=C["suave"], zorder=1)
    for xa, ya, xb, yb in gemelo.paredes:
        ax.plot([xa, xb], [ya, yb], color=C["pared"], linewidth=4.5, solid_capstyle="round", zorder=2)

    if ronda_recorrido is not None:
        puntos = [(p[0], p[1]) for p in gemelo.recorrido if len(p) < 3 or p[2] == ronda_recorrido]
        if len(puntos) > 1:
            ax.plot(*zip(*puntos), color=C["recorrido"], linewidth=1.6, alpha=0.7, zorder=3)

    grafo = gemelo.grafo
    for arista in grafo.aristas.values():
        a, b = grafo.nodos[arista.a], grafo.nodos[arista.b]
        ax.plot([a.x, b.x], [a.y, b.y], color=C["alerta"] if arista.bloqueada else C["arista"], linewidth=1.3,
                linestyle=(0, (4, 3)), zorder=3)
    for nodo in grafo.nodos.values():
        if nodo.marca_x is not None:
            ax.add_patch(Rectangle((nodo.marca_x - 6, nodo.marca_y - 6), 12, 12, facecolor=C["marca"],
                                   edgecolor=C["texto"], linewidth=0.8, zorder=4))
        ax.add_patch(plt.Circle((nodo.x, nodo.y), 7, facecolor="white", edgecolor=C["nodo"], linewidth=2, zorder=5))
        ax.text(nodo.x, nodo.y - 15, nodo.nombre, ha="center", va="top", fontsize=7, color=C["nodo"], zorder=5)

    faltan = {(round(a.x), round(a.y)) for a in gemelo.anomalias if a.tipo == "desaparecido" and a.estado == "pendiente"}
    for obra in gemelo.obras:
        falta = (round(obra.x), round(obra.y)) in faltan
        ax.add_patch(FancyBboxPatch((obra.x - 11, obra.y - 11), 22, 22, boxstyle="round,pad=0,rounding_size=4",
                                    facecolor="white" if falta else C["obra"],
                                    edgecolor=C["alerta"] if falta else "white", linewidth=1.8,
                                    linestyle="--" if falta else "-", zorder=6))
        arriba = obra.y + 60 < y1 - 30
        ax.text(obra.x, obra.y + (17 if arriba else -17), obra.nombre, ha="center", va="bottom" if arriba else "top",
                fontsize=7.5, color=C["alerta"] if falta else "#166534", fontweight="bold", zorder=6)

    if trayectoria and len(trayectoria) > 1:
        camino = _suavizar(trayectoria)
        xs, ys = zip(*camino)
        ax.plot(xs, ys, color=C["alerta"], linewidth=2.4, linestyle=(0, (5, 3)), zorder=7)
        ax.add_patch(plt.Circle(camino[0], 7, color=C["alerta"], zorder=8))
        ax.annotate("", xy=camino[-1], xytext=camino[max(0, len(camino) - 4)],
                    arrowprops=dict(arrowstyle="-|>", color=C["alerta"], lw=2.4, mutation_scale=20), zorder=8)

    robot = gemelo.robot
    if robot and robot.get("x") is not None:
        t = math.radians(robot.get("theta", 0.0))
        ax.add_patch(plt.Circle((robot["x"], robot["y"]), 17, facecolor=C["robot"], edgecolor="white", linewidth=1.5,
                                zorder=9))
        ax.plot([robot["x"], robot["x"] + 15 * math.cos(t)], [robot["y"], robot["y"] + 15 * math.sin(t)],
                color="white", linewidth=2.5, zorder=10)

    colocadas = []
    for anomalia in numerar_anomalias or []:
        x, y = anomalia.x, anomalia.y
        while any(math.hypot(x - cx, y - cy) < 26 for cx, cy in colocadas):
            x, y = x + 22, y + 14
        colocadas.append((x, y))
        ax.add_patch(plt.Circle((x, y), 14, color=C["alerta"], ec="white", linewidth=1.5, zorder=11))
        ax.text(x, y, anomalia.id, ha="center", va="center", fontsize=7, color="white", fontweight="bold", zorder=12)
    if marcar:
        _diana(ax, marcar[0], marcar[1], etiqueta)

    ax.plot([x0 + 15, x0 + 115], [y0 + 12, y0 + 12], color=C["texto"], linewidth=2, zorder=12)
    ax.text(x0 + 65, y0 + 18, "1 m", ha="center", va="bottom", fontsize=8, color=C["texto"], zorder=12)
    leyenda = [
        Line2D([], [], marker="o", color="w", markerfacecolor=C["robot"], markersize=9, label="Robot"),
        Line2D([], [], marker="o", color="w", markerfacecolor="white", markeredgecolor=C["nodo"], markersize=8,
               label="Nodo"),
        Line2D([], [], marker="s", color="w", markerfacecolor=C["marca"], markeredgecolor=C["texto"], markersize=7,
               label="Marca"),
        Line2D([], [], marker="s", color="w", markerfacecolor=C["obra"], markersize=9, label="Obra"),
        Line2D([], [], marker="o", color="w", markerfacecolor=C["alerta"], markersize=9, label="Alerta"),
    ]
    ax.legend(handles=leyenda, loc="upper center", bbox_to_anchor=(0.5, -0.01), ncol=5, frameon=False, fontsize=8)
    ax.set_xlim(x0, x1)
    ax.set_ylim(y0, y1)
    ax.set_aspect("equal")
    ax.axis("off")
    if titulo:
        fig.text(0.02, 0.985, titulo, ha="left", va="top", fontsize=12, fontweight="bold", color=C["texto"])
    if subtitulo:
        fig.text(0.02, 0.94, subtitulo, ha="left", va="top", fontsize=9, color=C["suave"])
    fig.tight_layout(rect=(0, 0, 1, 0.92 if titulo else 1))
    buffer = io.BytesIO()
    fig.savefig(buffer, format="png", facecolor="white")
    plt.close(fig)
    return buffer.getvalue()
