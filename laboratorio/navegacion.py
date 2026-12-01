"""Navegación con el plano medido: planificador A* lejos de las paredes, obstáculos nuevos y ayudas de los IR.

Lo usa P17. P16 tiene sus propias copias de `rayo` y `correccion_ir` (está validado y no se toca).
"""
import heapq
import math

import cv2
import numpy as np

import config

CELDA_CM = 2.0


def salida_de(museo):
    """Pose (x, y, theta) del robot recién salido de la base, en el plano. Si no está, (0, 0, 0)."""
    from nucleo.tipos import Pose
    s = museo.get("salida", {})
    return Pose(float(s.get("x", 0.0)), float(s.get("y", 0.0)), float(s.get("theta", 0.0)))


def circulo(x, y, r, lados=12):
    """Polígono de `lados` lados alrededor de un círculo, como paredes."""
    puntos = [(x + r * math.cos(2 * math.pi * k / lados), y + r * math.sin(2 * math.pi * k / lados))
              for k in range(lados + 1)]
    return [[a[0], a[1], b[0], b[1]] for a, b in zip(puntos, puntos[1:])]


def paredes_con_base(museo):
    """Paredes del plano, la base (caja de 12 x 36 cm pegada a su pared) y los obstáculos fijos (la columna...)."""
    bx, by = museo.get("base", [-36, 0])
    paredes = museo["paredes"] + [[bx, by - 18, bx + 12, by - 18], [bx + 12, by - 18, bx + 12, by + 18],
                                  [bx + 12, by + 18, bx, by + 18]]
    for o in museo.get("obstaculos", []):
        paredes += circulo(o["x"], o["y"], o["radio"])
    paredes += [list(e["pared"]) for e in museo.get("paredes_extra", [])]  # 01/12: lo que P15 no midió
    return paredes


def rayo(paredes, x, y, angulo_grados, maximo=80.0):
    """Distancia desde (x, y) hasta la primera pared en esa dirección (o maximo)."""
    dx, dy = math.cos(math.radians(angulo_grados)), math.sin(math.radians(angulo_grados))
    mejor = maximo
    for xa, ya, xb, yb in paredes:
        ex, ey = xb - xa, yb - ya
        den = dx * ey - dy * ex
        if abs(den) < 1e-9:
            continue
        t = ((xa - x) * ey - (ya - y) * ex) / den
        u = ((xa - x) * dy - (ya - y) * dx) / den
        if 0.0 < t < mejor and -0.01 <= u <= 1.01:
            mejor = t
    return mejor


def correccion_ir(paredes, pose, ir):
    """Desplazamiento (dx, dy) de la pose según los IR de la derecha y de delante, comparando con el plano.

    Solo frente a paredes planas (tres rayos del plano a ±12° parecidos) y si la diferencia es menor de 15 cm.
    """
    dx = dy = 0.0
    # 01/12: también los de la izquierda. En el pasillo de arriba (pared a la izquierda yendo a Da Vinci) la posición
    # se desviaba 12 cm sin corregirse y acabó tocando la pared. Solo con lecturas de 15 cm o menos (el ruido de los
    # IR en Da Vinci va de 16 a 28) y admitiendo hasta 20 cm de error (la deriva que se vio).
    for indice, angulo, ganancia, maximo, error_max in ((0, -75, 0.7, 20.0, 15.0), (1, -50, 0.4, 20.0, 15.0),
                                                        (3, 0, 0.4, 20.0, 15.0), (6, 75, 0.7, 15.0, 20.0),
                                                        (5, 50, 0.4, 15.0, 20.0)):
        medido = ir[indice]
        if medido > maximo:
            continue
        sx = pose.x + 17 * math.cos(math.radians(pose.theta + angulo))
        sy = pose.y + 17 * math.sin(math.radians(pose.theta + angulo))
        abanico = [rayo(paredes, sx, sy, pose.theta + angulo + d, 60.0) for d in (-12, 0, 12)]
        if max(abanico) - min(abanico) > 5.0:
            continue
        error = abanico[1] - medido
        if abs(error) > error_max:
            continue
        r = math.radians(pose.theta + angulo)
        dx += ganancia * error * math.cos(r)
        dy += ganancia * error * math.sin(r)
    return dx, dy


class Planificador:
    """Rejilla de CELDA_CM con la distancia a la pared más cercana; A* por las celdas a más de `holgura` cm."""

    def __init__(self, paredes, holgura, margenes_extra=(), radio=None):
        self.radio = radio or config.RADIO_ROBOT_CM
        self.paredes = paredes
        self.holgura = holgura
        self.obstaculos = []
        self.margenes_extra = [(m["x"], m["y"], m["radio"]) for m in margenes_extra]
        xs = [c for p in paredes for c in (p[0], p[2])]
        ys = [c for p in paredes for c in (p[1], p[3])]
        self.x0, self.y1 = min(xs) - 20, max(ys) + 20
        self.ancho = int((max(xs) - self.x0 + 21) / CELDA_CM)
        self.alto = int((self.y1 - min(ys) + 21) / CELDA_CM)
        self._calcular()

    def a_celda(self, x, y):
        return (min(self.alto - 1, max(0, int(round((self.y1 - y) / CELDA_CM)))),
                min(self.ancho - 1, max(0, int(round((x - self.x0) / CELDA_CM)))))

    def a_punto(self, f, c):
        return self.x0 + c * CELDA_CM, self.y1 - f * CELDA_CM

    def _calcular(self):
        lienzo = np.full((self.alto, self.ancho), 255, np.uint8)
        for xa, ya, xb, yb in self.paredes:
            fa, ca = self.a_celda(xa, ya)
            fb, cb = self.a_celda(xb, yb)
            cv2.line(lienzo, (ca, fa), (cb, fb), 0, 1)
        for xa, ya, xb, yb in self.paredes:
            for x, y in ((xa, ya), (xb, yb)):
                f, c = self.a_celda(x, y)
                cv2.circle(lienzo, (c, f), int(4.0 / CELDA_CM), 0, -1)
        for x, y, r in self.obstaculos + self.margenes_extra:
            f, c = self.a_celda(x, y)
            cv2.circle(lienzo, (c, f), max(1, int(r / CELDA_CM)), 0, -1)
        _, etiquetas = cv2.connectedComponents((lienzo > 0).astype(np.uint8), connectivity=4)
        f0, c0 = self.a_celda(0.0, 0.0)
        libre = (etiquetas == etiquetas[f0, c0]).astype(np.uint8)
        self.dist = cv2.distanceTransform(libre, cv2.DIST_L2, 5) * CELDA_CM

    def anadir_obstaculo(self, x, y, radio=12.0):
        self.obstaculos.append((x, y, radio))
        self._calcular()

    def libre(self, x, y, holgura=None):
        f, c = self.a_celda(x, y)
        return self.dist[f, c] >= (self.holgura if holgura is None else holgura)

    def _celda_libre_cercana(self, f, c):
        mejor, cual = None, None
        for df in range(-40, 41):
            for dc in range(-40, 41):
                ff, cc = f + df, c + dc
                if 0 <= ff < self.alto and 0 <= cc < self.ancho and self.dist[ff, cc] >= self.holgura:
                    d = df * df + dc * dc
                    if mejor is None or d < mejor:
                        mejor, cual = d, (ff, cc)
        return cual

    def camino(self, desde, hasta):
        """Lista de puntos (cm) cada CELDA_CM desde `desde` hasta `hasta`, o None si no hay paso."""
        inicio, fin = self.a_celda(*desde), self.a_celda(*hasta)
        cerca = 40.0 / CELDA_CM
        minimo = self.radio + 2.0

        def pasable(ff, cc):
            """Lejos de las paredes; o, en los 40 cm de la salida y de la llegada, al menos sin tocarlas."""
            if self.dist[ff, cc] >= self.holgura:
                return True
            return self.dist[ff, cc] >= minimo and (math.hypot(ff - inicio[0], cc - inicio[1]) <= cerca or
                                                     math.hypot(ff - fin[0], cc - fin[1]) <= cerca)

        if self.dist[inicio] < minimo:
            inicio = self._celda_libre_cercana(*inicio)
        if self.dist[fin] < minimo:
            fin = self._celda_libre_cercana(*fin)
            if fin is not None:
                # El destino cae dentro del margen de algo (p. ej. la papelera): se para en el punto libre más
                # cercano en vez de meterse hasta el destino pedido.
                hasta = self.a_punto(*fin)
        if inicio is None or fin is None:
            return None
        abiertos = [(0.0, inicio)]
        coste = {inicio: 0.0}
        padre = {inicio: None}
        while abiertos:
            _, actual = heapq.heappop(abiertos)
            if actual == fin:
                break
            f, c = actual
            for df, dc in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)):
                ff, cc = f + df, c + dc
                if not (0 <= ff < self.alto and 0 <= cc < self.ancho) or not pasable(ff, cc):
                    continue
                paso = math.hypot(df, dc) * (1.0 + 25.0 / max(self.dist[ff, cc], 1.0))
                nuevo = coste[actual] + paso
                if nuevo < coste.get((ff, cc), math.inf):
                    coste[(ff, cc)] = nuevo
                    padre[(ff, cc)] = actual
                    h = math.hypot(ff - fin[0], cc - fin[1])
                    heapq.heappush(abiertos, (nuevo + h, (ff, cc)))
        if fin not in padre:
            return None
        celdas, n = [], fin
        while n is not None:
            celdas.append(n)
            n = padre[n]
        puntos = [self.a_punto(f, c) for f, c in reversed(celdas)]
        return self._suavizar([desde] + puntos[1:-1] + [hasta] if len(puntos) > 2 else [desde, hasta])

    def _a_la_vista(self, a, b):
        n = max(2, int(math.dist(a, b) / CELDA_CM))
        return all(self.libre(a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n, self.holgura)
                   for k in range(1, n))

    def _suavizar(self, puntos):
        """Atajos en línea recta donde no se acerca a las paredes; después, un punto cada CELDA_CM."""
        claves, i = [puntos[0]], 0
        while i < len(puntos) - 1:
            j = len(puntos) - 1
            while j > i + 1 and not self._a_la_vista(puntos[i], puntos[j]):
                j -= 1
            claves.append(puntos[j])
            i = j
        ruta = [claves[0]]
        for a, b in zip(claves, claves[1:]):
            n = max(1, int(math.dist(a, b) / CELDA_CM))
            ruta += [(a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n) for k in range(1, n + 1)]
        return ruta


def radio_robot():
    return config.RADIO_ROBOT_CM
