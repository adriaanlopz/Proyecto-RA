"""Gemelo digital del museo: un único JSON con el entorno, el mapa, las obras, el robot y los eventos.

Es la fuente de verdad de la misión: la navegación y la vigilancia leen y escriben en él, el visor 3D lo
dibuja en directo y se guarda una copia por ronda para poder comparar.
"""
import json
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Optional

from mapa.grafo import Grafo
from nucleo.geometria import distancia


@dataclass
class Obra:
    """Objeto de referencia del museo: lo que tiene que estar en su sitio."""

    id: str
    nombre: str
    clase: str
    x: float
    y: float
    sala: Optional[str] = None
    ancho: Optional[float] = None
    alto: Optional[float] = None
    giro: float = 0.0
    decoracion: bool = False
    """Decoración del visor (cuadros, dinosaurio...): se dibuja, pero el robot no la vigila ni la ve."""


@dataclass
class Anomalia:
    """Algo que no cuadra con la referencia: objeto nuevo, obra desaparecida o intruso."""

    id: str
    tipo: str
    clase: str
    x: float
    y: float
    sala: Optional[str]
    descripcion: str
    ronda: int
    instante: float
    estado: str = "pendiente"
    decidido_por: Optional[str] = None
    foto: Optional[str] = None
    plano: Optional[str] = None
    trayectoria: list = field(default_factory=list)
    recordatorios: int = 0
    ancho: Optional[float] = None
    alto: Optional[float] = None
    que: Optional[str] = None
    """Qué es, en palabras, para los avisos y el visor: «objeto de unos 32 × 45 cm», «persona», «Obra 3»."""


@dataclass
class Gemelo:
    nombre: str = "Museo"
    salas: list = field(default_factory=list)
    paredes: list = field(default_factory=list)
    grafo: Grafo = field(default_factory=Grafo)
    obras: list = field(default_factory=list)
    anomalias: list = field(default_factory=list)
    eventos: list = field(default_factory=list)
    robot: dict = field(default_factory=lambda: {"x": 0.0, "y": 0.0, "theta": 0.0, "estado": "inicio", "bateria": None})
    intruso: Optional[dict] = None
    ronda: int = 0
    recorrido: list = field(default_factory=list)

    @classmethod
    def desde_museo(cls, ruta):
        """Crea el gemelo vacío a partir de la descripción del entorno (museo.json): salas y paredes."""
        ruta = Path(ruta)
        if not ruta.exists():
            return cls()
        datos = json.loads(ruta.read_text(encoding="utf-8"))
        return cls(nombre=datos.get("nombre", "Museo"), salas=datos.get("salas", []), paredes=datos.get("paredes", []))

    def sala_de(self, x, y):
        for sala in self.salas:
            if sala["x0"] <= x <= sala["x1"] and sala["y0"] <= y <= sala["y1"]:
                return sala["nombre"]
        return None

    def dentro_del_museo(self, x, y, margen=0.0):
        if not self.salas:
            return True
        return any(s["x0"] + margen <= x <= s["x1"] - margen and s["y0"] + margen <= y <= s["y1"] - margen
                   for s in self.salas)

    def obra_mas_cercana(self, x, y, excluir=None):
        candidatas = [o for o in self.obras if o.id != excluir]
        if not candidatas:
            return None
        return min(candidatas, key=lambda o: distancia(o.x, o.y, x, y))

    def nueva_obra(self, clase, x, y, nombre=None, ancho=None, alto=None):
        numero = 1 + max([int(o.id[1:]) for o in self.obras if o.id[1:].isdigit()] or [0])
        nombre = nombre or (f"Obra {numero}" if clase == "objeto" else f"{clase.capitalize()} {numero}")
        obra = Obra(f"O{numero}", nombre, clase, x, y, self.sala_de(x, y),
                    round(ancho, 1) if ancho else None, round(alto, 1) if alto else None)
        self.obras.append(obra)
        return obra

    def quitar_obra(self, id_obra):
        self.obras = [o for o in self.obras if o.id != id_obra]

    def nueva_anomalia(self, tipo, clase, x, y, descripcion, instante, ancho=None, alto=None, que=None):
        anomalia = Anomalia(f"A{len(self.anomalias) + 1}", tipo, clase, x, y, self.sala_de(x, y), descripcion,
                            self.ronda, instante, ancho=round(ancho, 1) if ancho else None,
                            alto=round(alto, 1) if alto else None, que=que or clase)
        self.anomalias.append(anomalia)
        return anomalia

    def anomalia(self, id_anomalia):
        return next((a for a in self.anomalias if a.id == id_anomalia), None)

    def registrar(self, texto, instante=None, tipo="info"):
        self.eventos.append({"instante": round(instante if instante is not None else time.time(), 2),
                             "ronda": self.ronda, "texto": texto, "tipo": tipo})

    def actualizar_robot(self, pose, estado=None, bateria=None):
        """Actualiza la pose del robot y añade un punto al recorrido si se ha movido más de 5 cm."""
        ultimo = self.recorrido[-1] if self.recorrido else None
        if ultimo is None or distancia(ultimo[0], ultimo[1], pose.x, pose.y) > 5.0:
            self.recorrido.append([round(pose.x, 1), round(pose.y, 1), self.ronda])
            del self.recorrido[:-3000]
        self.robot.update({"x": round(pose.x, 1), "y": round(pose.y, 1), "theta": round(pose.theta, 1)})
        if estado:
            self.robot["estado"] = estado
        if bateria is not None:
            self.robot["bateria"] = bateria

    def a_dict(self):
        return {"nombre": self.nombre, "ronda": self.ronda, "salas": self.salas, "paredes": self.paredes,
                "grafo": self.grafo.a_dict(), "obras": [asdict(o) for o in self.obras],
                "anomalias": [asdict(a) for a in self.anomalias], "eventos": self.eventos[-200:],
                "robot": self.robot, "intruso": self.intruso, "recorrido": self.recorrido}

    @classmethod
    def desde_dict(cls, datos):
        return cls(nombre=datos.get("nombre", "Museo"), salas=datos.get("salas", []),
                   paredes=datos.get("paredes", []), grafo=Grafo.desde_dict(datos.get("grafo", {})),
                   obras=[Obra(**o) for o in datos.get("obras", [])],
                   anomalias=[Anomalia(**a) for a in datos.get("anomalias", [])],
                   eventos=datos.get("eventos", []), robot=datos.get("robot", {}),
                   intruso=datos.get("intruso"), ronda=datos.get("ronda", 0),
                   recorrido=datos.get("recorrido", []))

    def guardar(self, carpeta, copia_de_ronda=False):
        """Escribe gemelo.json (estado actual) y, si se pide, una copia fija de la ronda."""
        carpeta = Path(carpeta)
        carpeta.mkdir(parents=True, exist_ok=True)
        texto = json.dumps(self.a_dict(), ensure_ascii=False, indent=1)
        temporal = carpeta / "gemelo.json.tmp"
        temporal.write_text(texto, encoding="utf-8")
        for intento in range(5):
            try:
                temporal.replace(carpeta / "gemelo.json")
                break
            except PermissionError:
                time.sleep(0.05 * (intento + 1))
        if copia_de_ronda:
            (carpeta / f"gemelo_ronda_{self.ronda:02d}.json").write_text(texto, encoding="utf-8")

    @classmethod
    def cargar(cls, carpeta):
        ruta = Path(carpeta) / "gemelo.json"
        if not ruta.exists():
            return None
        return cls.desde_dict(json.loads(ruta.read_text(encoding="utf-8")))
