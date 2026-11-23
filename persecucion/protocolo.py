"""Protocolo de persecución: máquina de estados que decide cómo seguir a un intruso.

    CONFIRMANDO → SIGUIENDO → (lo pierde) → BUSCANDO → TERMINADA
                      └──────────── (tiempo, zona o lo pierde del todo) ──┘

El robot es unas cuatro veces más lento que una persona andando, así que el objetivo no es atraparla sino
seguirla y documentar por dónde va, sin acercarse a menos de la distancia mínima y sin salir del museo.
Es una función pura del tiempo y de las observaciones: no mueve el robot, solo devuelve las velocidades.
"""
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional


class EstadoPersecucion(Enum):
    CONFIRMANDO = "confirmando"
    SIGUIENDO = "siguiendo"
    BUSCANDO = "buscando"
    TERMINADA = "terminada"


@dataclass
class Parametros:
    imagenes_confirmacion: int = 5
    tiempo_confirmacion_s: float = 2.0
    velocidad_max: float = 25.0
    velocidad_giro_max: float = 60.0
    velocidad_busqueda: float = 40.0
    distancia_seguimiento: float = 100.0
    distancia_minima: float = 70.0
    tiempo_max_s: float = 30.0
    tiempo_perdido_s: float = 3.0
    intervalo_aviso_s: float = 5.0
    ganancia_giro: float = 2.0
    ganancia_avance: float = 0.5

    @classmethod
    def desde_config(cls, cfg):
        return cls(imagenes_confirmacion=cfg.IMAGENES_CONFIRMACION, velocidad_max=cfg.VELOCIDAD_MAX_PERSECUCION_CM_S,
                   velocidad_giro_max=cfg.VELOCIDAD_GIRO_PERSECUCION_GRADOS_S, velocidad_busqueda=cfg.VELOCIDAD_BUSQUEDA_GRADOS_S,
                   distancia_seguimiento=cfg.DISTANCIA_SEGUIMIENTO_CM, distancia_minima=cfg.DISTANCIA_MINIMA_CM,
                   tiempo_max_s=cfg.TIEMPO_MAX_PERSECUCION_S, tiempo_perdido_s=cfg.TIEMPO_PERDIDO_S,
                   intervalo_aviso_s=cfg.INTERVALO_AVISO_POSICION_S)


@dataclass
class Comando:
    v: float
    w: float
    estado: EstadoPersecucion
    avisos: list = field(default_factory=list)
    motivo_fin: Optional[str] = None


class ProtocoloPersecucion:
    """Se llama a actualizar() en cada ciclo con el intruso visto (rumbo y distancia) o None."""

    def __init__(self, parametros, instante):
        self.p = parametros
        self.estado = EstadoPersecucion.CONFIRMANDO
        self.inicio = instante
        self.inicio_seguimiento = None
        self.visto_por_ultima_vez = instante
        self.ultimo_aviso = None
        self.inicio_busqueda = None
        self.ultimo_rumbo = 0.0
        self.confirmaciones = 0
        self.motivo_fin = None

    def _limitar(self, valor, maximo):
        return max(-maximo, min(maximo, valor))

    def _terminar(self, motivo):
        self.estado = EstadoPersecucion.TERMINADA
        self.motivo_fin = motivo
        return Comando(0.0, 0.0, self.estado, ["fin"], motivo)

    def actualizar(self, t, intruso=None, dentro_de_zona=True):
        """intruso: (rumbo grados, distancia cm o None). dentro_de_zona: el robot sigue dentro del museo."""
        if self.estado == EstadoPersecucion.TERMINADA:
            return Comando(0.0, 0.0, self.estado, [], self.motivo_fin)
        if intruso is not None:
            self.visto_por_ultima_vez = t
            self.ultimo_rumbo = intruso[0]

        if self.estado == EstadoPersecucion.CONFIRMANDO:
            if intruso is not None:
                self.confirmaciones += 1
            if self.confirmaciones >= self.p.imagenes_confirmacion:
                self.estado = EstadoPersecucion.SIGUIENDO
                self.inicio_seguimiento = t
                self.ultimo_aviso = t
                return Comando(0.0, 0.0, self.estado, ["inicio"])
            if t - self.inicio > self.p.tiempo_confirmacion_s:
                return self._terminar("descartado")
            return Comando(0.0, 0.0, self.estado)

        if not dentro_de_zona:
            return self._terminar("zona")
        if t - self.inicio_seguimiento > self.p.tiempo_max_s:
            return self._terminar("tiempo")

        avisos = []
        if self.estado == EstadoPersecucion.SIGUIENDO:
            if intruso is None:
                if t - self.visto_por_ultima_vez > self.p.tiempo_perdido_s:
                    self.estado = EstadoPersecucion.BUSCANDO
                    self.inicio_busqueda = t
                    return Comando(0.0, 0.0, self.estado, ["perdido"])
                return Comando(0.0, 0.0, self.estado)
            rumbo, dist = intruso
            w = self._limitar(self.p.ganancia_giro * rumbo, self.p.velocidad_giro_max)
            v = 0.0
            if dist is not None and dist > self.p.distancia_minima:
                v = self._limitar(self.p.ganancia_avance * (dist - self.p.distancia_seguimiento), self.p.velocidad_max)
                v = max(0.0, v)
                if abs(rumbo) > 30.0:
                    v *= 0.3
            if t - self.ultimo_aviso >= self.p.intervalo_aviso_s:
                self.ultimo_aviso = t
                avisos.append("posicion")
            return Comando(v, w, self.estado, avisos)

        if intruso is not None:
            self.estado = EstadoPersecucion.SIGUIENDO
            self.ultimo_aviso = t
            return Comando(0.0, 0.0, self.estado, ["reencontrado"])
        if t - self.inicio_busqueda > 360.0 / self.p.velocidad_busqueda:
            return self._terminar("perdido")
        sentido = 1.0 if self.ultimo_rumbo >= 0 else -1.0
        return Comando(0.0, sentido * self.p.velocidad_busqueda, self.estado)
