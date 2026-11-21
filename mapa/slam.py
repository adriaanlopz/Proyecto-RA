"""SLAM topológico: construye el grafo con las marcas y corrige la deriva con el cierre de bucle.

Cada nodo es la parada del robot delante de una marca. Hay dos tipos de medida entre nodos:
  - odometría: el desplazamiento medido al ir de un nodo a otro (acumula error con la distancia);
  - cámara: desde un nodo se ve la marca de otro nodo ya conocido (error pequeño y que no se acumula).
Cuando una medida de cámara une nodos lejanos en el grafo, hay un bucle. Las posiciones de todos los nodos se
recalculan por mínimos cuadrados ponderados, con el nodo BASE fijo en el origen, y el error acumulado se
reparte entre los tramos del bucle (Grisetti et al., 2010, en versión lineal porque el rumbo lo da la
odometría del Create 3, que es mucho más estable que la distancia).
"""
from dataclasses import dataclass

import numpy as np

from nucleo.geometria import distancia


@dataclass
class Restriccion:
    a: str
    b: str
    dx: float
    dy: float
    peso: float
    tipo: str


class SlamTopologico:
    """Medidas entre nodos y optimización de sus posiciones."""

    def __init__(self, grafo, peso_odometria=1.0, peso_camara=4.0, fijo="BASE"):
        self.grafo = grafo
        self.peso_odometria = peso_odometria
        self.peso_camara = peso_camara
        self.fijo = fijo
        self.restricciones = []
        self.offsets_marca = {}
        self.historial = []

    def anadir_odometria(self, a, b, dx, dy):
        """El robot ha ido del nodo a al nodo b y la odometría ha medido (dx, dy) en el mapa."""
        self.restricciones.append(Restriccion(a, b, dx, dy, self.peso_odometria, "odometria"))

    def anadir_vista(self, a, b, marca_dx, marca_dy):
        """Desde el nodo a se ve la marca del nodo b a (marca_dx, marca_dy) en el mapa.

        Como cada nodo está a una distancia fija de su marca (offsets_marca), se convierte en una medida
        entre las paradas a y b.
        """
        ox, oy = self.offsets_marca.get(b, (0.0, 0.0))
        self.restricciones.append(Restriccion(a, b, marca_dx - ox, marca_dy - oy, self.peso_camara, "camara"))

    def es_cierre_de_bucle(self, a, b):
        """True si la vista une nodos que no son vecinos directos (hay un bucle que corregir)."""
        return self.grafo.arista(a, b) is None

    def optimizar(self):
        """Recalcula las posiciones de los nodos. Devuelve (corrección máxima, residuo medio) en cm."""
        nombres = [n for n in self.grafo.nodos if n != self.fijo]
        if not nombres or not self.restricciones:
            return 0.0, 0.0
        indice = {n: i for i, n in enumerate(nombres)}
        filas, valores, pesos = [], [], []
        for r in self.restricciones:
            if r.a not in self.grafo.nodos or r.b not in self.grafo.nodos:
                continue
            for eje, medida in ((0, r.dx), (1, r.dy)):
                fila = np.zeros(2 * len(nombres))
                valor = medida
                if r.b in indice:
                    fila[2 * indice[r.b] + eje] += 1.0
                else:
                    valor -= (self.grafo.nodos[r.b].x, self.grafo.nodos[r.b].y)[eje]
                if r.a in indice:
                    fila[2 * indice[r.a] + eje] -= 1.0
                else:
                    valor += (self.grafo.nodos[r.a].x, self.grafo.nodos[r.a].y)[eje]
                filas.append(fila)
                valores.append(valor)
                pesos.append(np.sqrt(r.peso))
        if not filas:
            return 0.0, 0.0
        a = np.array(filas) * np.array(pesos)[:, None]
        b = np.array(valores) * np.array(pesos)
        solucion, *_ = np.linalg.lstsq(a, b, rcond=None)
        residuo = a @ solucion - b
        correccion = 0.0
        for nombre, i in indice.items():
            nodo = self.grafo.nodos[nombre]
            nx, ny = float(solucion[2 * i]), float(solucion[2 * i + 1])
            correccion = max(correccion, distancia(nodo.x, nodo.y, nx, ny))
            nodo.x, nodo.y = nx, ny
            if nombre in self.offsets_marca and nodo.marca is not None:
                ox, oy = self.offsets_marca[nombre]
                nodo.marca_x, nodo.marca_y = nx + ox, ny + oy
        for arista in self.grafo.aristas.values():
            na, nb = self.grafo.nodos[arista.a], self.grafo.nodos[arista.b]
            arista.coste = distancia(na.x, na.y, nb.x, nb.y)
        medio = float(np.sqrt(np.mean(residuo ** 2)))
        self.historial.append((correccion, medio))
        return correccion, medio
