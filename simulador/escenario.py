"""Escenario de demostración: un museo de dos salas unidas por una puerta, con seis marcas y cuatro obras.

Coordenadas en cm con el origen en la base de carga y el robot mirando hacia +x.
  - La marca 0 está en la pared, detrás de la base: ancla el mapa y relocaliza al robot al volver.
  - La marca 3 está en un soporte justo al pasar la puerta, para que se vea desde la Sala 1.
  - Antes de la ronda 1 aparece una mochila en la Sala 2 y desaparece la escultura (un peluche).
  - En la ronda 1, cuando el robot entra en la Sala 2, aparece un intruso que huye hacia la Sala 1.
"""
from simulador.mundo import Intruso, MarcaMundo, Mundo, ObjetoMundo

MUSEO = {
    "nombre": "Museo de demostración (simulado)",
    "salas": [
        {"nombre": "Sala 1", "x0": -50, "y0": -200, "x1": 250, "y1": 200},
        {"nombre": "Sala 2", "x0": 250, "y0": -200, "x1": 550, "y1": 200},
    ],
    "paredes": [
        [-50, -200, 550, -200], [550, -200, 550, 200], [550, 200, -50, 200], [-50, 200, -50, -200],
        [250, -200, 250, -60], [250, 80, 250, 200],
    ],
}


def crear_mundo():
    marcas = [
        MarcaMundo(0, -50, 0, 0),
        MarcaMundo(1, 120, 200, -90),
        MarcaMundo(2, 120, -200, 90),
        MarcaMundo(3, 330, 10, 180),
        MarcaMundo(4, 400, 200, -90),
        MarcaMundo(5, 550, 0, 180),
        MarcaMundo(6, 400, -200, 90),
    ]
    objetos = [
        ObjetoMundo("Jarrón", "jarrón", 0, 150),
        ObjetoMundo("Planta", "planta", 0, -150),
        ObjetoMundo("Silla", "silla", 330, 150, radio=20),
        ObjetoMundo("Escultura", "peluche", 470, -110),
        ObjetoMundo("Mochila", "mochila", 505, 150, presente=False),
    ]
    intruso = Intruso("persona", [(500, -130), (420, -60), (300, 10), (150, 20), (60, 0)], velocidad=12.0)
    paredes = [tuple(p) for p in MUSEO["paredes"]]
    return Mundo(paredes, marcas, objetos, intruso, base=(0.0, 0.0))


def al_empezar_ronda(mundo):
    """Función que la misión llama al empezar cada ronda para cambiar el museo."""
    def cambiar(ronda):
        if ronda == 1:
            mundo.objeto("Mochila").presente = True
            mundo.objeto("Escultura").presente = False
    return cambiar


def al_llegar_a_nodo(mundo):
    """Función que la misión llama al llegar a cada nodo: el intruso entra cuando el robot llega a la Sala 2."""
    def llegar(ronda, nodo, pose):
        if ronda == 1 and pose.x > 300 and not mundo.intruso.activo and mundo.intruso.tramo == 0:
            mundo.intruso.activar()
    return llegar
