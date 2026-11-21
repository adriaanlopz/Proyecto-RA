"""Plano del museo en PNG para los avisos: salas, mapa, obras, robot y un punto rojo donde está la anomalía."""
import io
import math

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402


def dibujar_plano(gemelo, marcar=None, titulo=None):
    """PNG (bytes) del plano. marcar: (x, y) en cm del punto que hay que señalar."""
    fig, ax = plt.subplots(figsize=(6, 4.5), dpi=110)
    for sala in gemelo.salas:
        ax.add_patch(plt.Rectangle((sala["x0"], sala["y0"]), sala["x1"] - sala["x0"], sala["y1"] - sala["y0"],
                                   facecolor="#F3F4F6", edgecolor="#9CA3AF", linewidth=1))
        ax.text((sala["x0"] + sala["x1"]) / 2, sala["y1"] - 15, sala["nombre"], ha="center", va="top",
                fontsize=9, color="#6B7280")
    for x1, y1, x2, y2 in gemelo.paredes:
        ax.plot([x1, x2], [y1, y2], color="#374151", linewidth=3)
    grafo = gemelo.grafo
    for arista in grafo.aristas.values():
        a, b = grafo.nodos[arista.a], grafo.nodos[arista.b]
        ax.plot([a.x, b.x], [a.y, b.y], color="#93C5FD", linewidth=1.5, linestyle="--" if arista.bloqueada else "-")
    for nodo in grafo.nodos.values():
        ax.plot(nodo.x, nodo.y, "o", color="#1E3A8A", markersize=6)
        ax.text(nodo.x, nodo.y + 12, nodo.nombre, ha="center", fontsize=7, color="#1E3A8A")
    for obra in gemelo.obras:
        ax.plot(obra.x, obra.y, "s", color="#16A34A", markersize=8)
        ax.text(obra.x, obra.y - 20, obra.nombre, ha="center", fontsize=7, color="#166534")
    robot = gemelo.robot
    if robot:
        ax.plot(robot["x"], robot["y"], "o", color="#F59E0B", markersize=10)
        t = math.radians(robot.get("theta", 0))
        ax.arrow(robot["x"], robot["y"], 25 * math.cos(t), 25 * math.sin(t), head_width=8, color="#B45309")
    if marcar:
        ax.plot(marcar[0], marcar[1], "o", color="#DC2626", markersize=14, alpha=0.85)
        ax.plot(marcar[0], marcar[1], "o", color="white", markersize=4)
    ax.set_aspect("equal")
    ax.axis("off")
    if titulo:
        ax.set_title(titulo, fontsize=10)
    buffer = io.BytesIO()
    fig.savefig(buffer, format="png", bbox_inches="tight")
    plt.close(fig)
    return buffer.getvalue()
