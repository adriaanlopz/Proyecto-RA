"""Grafo topológico del museo: nodos (paradas delante de cada marca) y aristas (tramos recorridos)."""
import heapq
import math
from dataclasses import asdict, dataclass
from typing import Optional

from nucleo.geometria import distancia


@dataclass
class Nodo:
    """Parada del robot. Si tiene marca, guarda su id y su pose estimada en el mapa."""

    nombre: str
    x: float
    y: float
    theta: float = 0.0
    marca: Optional[int] = None
    marca_x: Optional[float] = None
    marca_y: Optional[float] = None
    marca_theta: Optional[float] = None
    sala: Optional[str] = None


@dataclass
class Arista:
    a: str
    b: str
    coste: float
    bloqueada: bool = False


class Grafo:
    """Grafo no dirigido con Dijkstra y recorrido de ronda."""

    def __init__(self):
        self.nodos = {}
        self.aristas = {}

    @staticmethod
    def _clave(a, b):
        return tuple(sorted((a, b)))

    def anadir_nodo(self, nodo):
        self.nodos[nodo.nombre] = nodo
        return nodo

    def anadir_arista(self, a, b, coste=None):
        if a == b:
            return None
        if coste is None:
            coste = distancia(self.nodos[a].x, self.nodos[a].y, self.nodos[b].x, self.nodos[b].y)
        arista = Arista(*self._clave(a, b), coste)
        self.aristas[self._clave(a, b)] = arista
        return arista

    def arista(self, a, b):
        return self.aristas.get(self._clave(a, b))

    def bloquear(self, a, b, bloqueada=True):
        arista = self.arista(a, b)
        if arista:
            arista.bloqueada = bloqueada

    def desbloquear_todas(self):
        for arista in self.aristas.values():
            arista.bloqueada = False

    def vecinos(self, nombre):
        for (a, b), arista in self.aristas.items():
            if arista.bloqueada:
                continue
            if a == nombre:
                yield b, arista.coste
            elif b == nombre:
                yield a, arista.coste

    def nodo_de_marca(self, id_marca):
        for nodo in self.nodos.values():
            if nodo.marca == id_marca:
                return nodo
        return None

    def mas_cercano(self, x, y):
        return min(self.nodos.values(), key=lambda n: distancia(n.x, n.y, x, y))

    def dijkstra(self, origen, destino):
        """Camino de menor coste (lista de nombres) y su coste; ([], inf) si no hay camino."""
        mejor = {origen: 0.0}
        previo = {}
        cola = [(0.0, origen)]
        while cola:
            coste, actual = heapq.heappop(cola)
            if actual == destino:
                camino = [actual]
                while camino[-1] in previo:
                    camino.append(previo[camino[-1]])
                return camino[::-1], coste
            if coste > mejor.get(actual, math.inf):
                continue
            for vecino, c in self.vecinos(actual):
                nuevo = coste + c
                if nuevo < mejor.get(vecino, math.inf):
                    mejor[vecino] = nuevo
                    previo[vecino] = actual
                    heapq.heappush(cola, (nuevo, vecino))
        return [], math.inf

    def recorrido_ronda(self, origen):
        """Orden de visita de todos los nodos: siempre el más cercano por el grafo (vecino más próximo)."""
        pendientes = set(self.nodos) - {origen}
        orden, actual = [], origen
        while pendientes:
            costes = {n: self.dijkstra(actual, n)[1] for n in pendientes}
            siguiente = min(costes, key=costes.get)
            if math.isinf(costes[siguiente]):
                break
            orden.append(siguiente)
            pendientes.discard(siguiente)
            actual = siguiente
        return orden

    def a_dict(self):
        return {"nodos": [asdict(n) for n in self.nodos.values()],
                "aristas": [asdict(a) for a in self.aristas.values()]}

    @classmethod
    def desde_dict(cls, datos):
        grafo = cls()
        for n in datos.get("nodos", []):
            grafo.anadir_nodo(Nodo(**n))
        for a in datos.get("aristas", []):
            arista = grafo.anadir_arista(a["a"], a["b"], a["coste"])
            arista.bloqueada = a.get("bloqueada", False)
        return grafo
