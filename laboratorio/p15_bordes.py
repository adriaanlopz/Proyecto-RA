"""P15 · Seguir los bordes: recorre el circuito por su derecha a unos 6 cm de la pared, entra en las salas y guarda
los datos para sacar el plano (python -m laboratorio.mapa_bordes).

  - Salida: sale de la base, gira a la derecha, avanza 50 cm y vuelve a girar a la derecha, para engancharse a la
    pared de la base POR DEBAJO de ella; así recorre todo el circuito y termina antes de llegar a la base, sin tocarla.
  - Busca una pared: recto hasta tener algo delante.
  - Esquina (algo delante): gira sobre sí mismo a la izquierda hasta tener el frente libre.
  - Pared a la derecha: la sigue a DISTANCIA_CM.
  - Se acaba la pared (puerta de una sala, extremo de una pared, pasillo del cubo): la rodea con una curva cuyo centro
    es el propio extremo (radio = radio del robot + distancia), así pasa al otro lado y entra en la sala.
    Si da casi una vuelta entera sin encontrar pared, vuelve a buscar una.
Se para al llegar otra vez cerca de la base (a 70 cm de la salida), al volver al punto donde enganchó la primera pared,
al acabar el tiempo o si lo levantan. Se ve en directo. Los datos van a datos/recorridos/bordes_ultimo.json.

    python -m laboratorio.p15_bordes
    python -m laboratorio.p15_bordes --distancia 8 --salida 0
"""
import argparse
import json
import math
import shutil
import time
from pathlib import Path

import config
from laboratorio.comun import con_robot, modo_sin_portatil
from laboratorio.navegacion import salida_de
from laboratorio.ruta_ensenada import Vista
from mapa.localizador import Localizador
from nucleo.geometria import normalizar_angulo
from nucleo.tipos import Pose

VELOCIDAD_CM_S = 8.0
VELOCIDAD_BORDE_CM_S = 6.0
RADIO_CURVA_CM = 25.0
ZONA_BASE_CM = 70.0
FICHERO_DATOS = config.DATOS / "recorridos" / "bordes_ultimo.json"
MENSAJES = {"buscar": "Busco una pared: voy recto.", "esquina": "Esquina: giro a la izquierda.",
            "pared": "Pared a la derecha: la sigo.", "borde": "Se acaba la pared: la rodeo."}


def argumentos():
    p = argparse.ArgumentParser()
    p.add_argument("--segundos", type=float, default=1500.0)
    p.add_argument("--distancia", type=float, default=3.0, help="cm de la pared a la derecha (3: rozando)")
    p.add_argument("--salida", type=float, default=0.0,
                   help="cm que baja al salir antes de buscar la pared y parar antes de la base (0: sale recto)")
    p.add_argument("--continuar", help="json de una vuelta cortada: sigue desde donde se quedó, sin salir de la base")
    p.add_argument("--con-ir", action="store_true",
                   help="sigue la pared a --distancia con los IR en vez de ir chocando con ella")
    p.add_argument("--sin-ventana", action="store_true")
    return p.parse_args()


ARGS = argumentos()


class Seguidor:
    """Seguidor de pared por la derecha. ir en el orden de ANGULOS_IR (-75 ... +75)."""

    def __init__(self, distancia):
        self.d = distancia
        self.estado = "buscar"
        self.giro_sin_pared = 0.0
        self.theta_anterior = None

    def _poner(self, estado, v, w):
        if estado != self.estado:
            print(MENSAJES[estado])
        self.estado = estado
        return v, w

    def mando(self, ir, theta):
        derecha = min(ir[0], ir[1] * 0.8)
        delante = min(ir[3], ir[2] * 0.85, ir[4] * 0.85)
        if self.estado == "borde" and self.theta_anterior is not None:
            self.giro_sin_pared += abs(normalizar_angulo(theta - self.theta_anterior))
        self.theta_anterior = theta
        if delante < 7.0 or (self.estado == "esquina" and delante < 20.0):
            return self._poner("esquina", 0.0, 30.0)
        if derecha <= self.d + 12.0:
            self.giro_sin_pared = 0.0
            v = VELOCIDAD_CM_S if delante > 20.0 else 5.0
            return self._poner("pared", v, max(-35.0, min(35.0, -4.0 * (derecha - self.d))))
        if self.estado == "buscar" or self.giro_sin_pared > 300.0:
            return self._poner("buscar", VELOCIDAD_CM_S, 0.0)
        radio = config.RADIO_ROBOT_CM + self.d + 3.0
        return self._poner("borde", VELOCIDAD_BORDE_CM_S, -math.degrees(VELOCIDAD_BORDE_CM_S / radio))


class SeguidorChoque:
    """Va chocando por la derecha: curva suave a la derecha hasta tocar la pared; al tocar, se separa 2 cm y gira
    20° a la izquierda. Si da casi una vuelta sin tocar nada, va recto hasta chocar con algo."""

    def __init__(self):
        self.estado = "buscar"
        self.giro = 0.0
        self.theta_anterior = None

    def tocado(self):
        self.estado, self.giro, self.theta_anterior = "pared", 0.0, None

    def mando(self, ir, theta):
        if self.estado == "pared" and self.theta_anterior is not None:
            self.giro += abs(normalizar_angulo(theta - self.theta_anterior))
        self.theta_anterior = theta
        if self.estado == "buscar" or self.giro > 330.0:
            if self.estado != "buscar":
                print(MENSAJES["buscar"])
            self.estado = "buscar"
            return VELOCIDAD_CM_S, 0.0
        return VELOCIDAD_CM_S, -math.degrees(VELOCIDAD_CM_S / RADIO_CURVA_CM)


def guardar(muestras, choques, distancia, imagen):
    """Guarda los datos en bordes_ultimo.json y una copia con fecha (json + png) que no se sobrescribe nunca."""
    FICHERO_DATOS.parent.mkdir(parents=True, exist_ok=True)
    datos = {"fecha": time.strftime("%Y-%m-%d %H:%M"), "distancia_cm": distancia,
             "campos": ["t", "x", "y", "theta", "estado", "ir -75", "-50", "-25", "0", "25", "50", "75"],
             "muestras": muestras, "choques": choques}
    texto = json.dumps(datos, ensure_ascii=False)
    FICHERO_DATOS.write_text(texto, encoding="utf-8")
    copia = FICHERO_DATOS.parent / f"bordes_{time.strftime('%Y%m%d_%H%M%S')}.json"
    copia.write_text(texto, encoding="utf-8")
    if Path(imagen).exists():
        shutil.copy(imagen, copia.with_suffix(".png"))
    return copia


async def recto_vigilando(robot, cm):
    """Avanza recto hasta cm, pero se para antes si tiene algo delante a 12 cm o toca con el parachoques."""
    inicio = await robot.leer_pose()
    robot.limpiar_eventos()
    while not robot.choque and not robot.levantado:
        pose = await robot.leer_pose()
        if math.hypot(pose.x - inicio.x, pose.y - inicio.y) >= cm:
            break
        ir = await robot.leer_ir()
        if min(ir[3], ir[2] * 0.85, ir[4] * 0.85) < 12.0:
            print("Algo delante al salir: corto la salida aquí.")
            break
        await robot.velocidades(VELOCIDAD_CM_S, 0.0)
        await robot.esperar(config.PERIODO_CONTROL_S)
    await robot.parar()
    robot.limpiar_eventos()


async def prueba(robot):
    lienzo = {"nombre": "Circuito nuevo", "paredes": [], "salas": []}
    vista = Vista(lienzo, "Siguiendo los bordes · plano en blanco", [f"A {ARGS.distancia:.0f} cm de la pared, por su derecha" if ARGS.con_ir
                   else "Chocando con la pared por su derecha"],
                  ventana=not ARGS.sin_ventana)
    print(f"Batería: {await robot.bateria()} % · en directo: {vista.url}")
    loc = Localizador()
    meta = None
    if ARGS.continuar:
        anterior = json.loads(Path(ARGS.continuar).read_text(encoding="utf-8"))
        _, x, y, theta = anterior["muestras"][-1][:4]
        meta = tuple(anterior["choques"][0][:2])
        print(f"Sigo la vuelta de {anterior['fecha']} desde ({x:.0f}, {y:.0f}) hasta su primer choque "
              f"({meta[0]:.0f}, {meta[1]:.0f}).")
        loc.fijar(await robot.leer_pose(), Pose(x, y, theta))
    else:
        print("Salgo de la base: 30 cm marcha atrás y media vuelta.")
        await robot.avanzar(-30)
        await robot.girar(180)
        loc.fijar(await robot.leer_pose(), salida_de(json.loads(config.FICHERO_MUSEO.read_text(encoding="utf-8"))))
    robot.limpiar_eventos()
    if ARGS.salida > 0:
        print(f"Salida: giro a la derecha, bajo {ARGS.salida:.0f} cm y busco la pared de la base por debajo de ella.")
        await robot.girar(-90)
        await recto_vigilando(robot, ARGS.salida)
        await robot.girar(-90)
    seguidor = Seguidor(ARGS.distancia) if ARGS.con_ir else SeguidorChoque()
    if meta and not ARGS.con_ir:
        seguidor.tocado()
    print("Modo: " + (f"sigo la pared a {ARGS.distancia:.0f} cm con los IR." if ARGS.con_ir else
                      "voy chocando con la pared por la derecha."))
    camino, puntos, muestras, choques = [], [], [], []
    recorrido, enganche, desde_enganche, quieto = 0.0, None, 0.0, None
    inicio = robot.ahora()
    guardado = inicio
    robot.limpiar_eventos()
    try:
        while robot.ahora() - inicio < ARGS.segundos and not robot.levantado:
            pose = loc.a_mapa(await robot.leer_pose())
            ir = await robot.leer_ir()
            if camino:
                paso = math.dist(camino[-1], (pose.x, pose.y))
                recorrido += paso
                desde_enganche += paso if enganche else 0.0
            camino.append((pose.x, pose.y))
            muestras.append([round(robot.ahora() - inicio, 2), round(pose.x, 1), round(pose.y, 1),
                             round(pose.theta, 1), seguidor.estado] + [round(min(d, 999.0), 1) for d in ir])
            for a, d in zip((-75, -50, -25, 0, 25, 50, 75), ir):
                if d <= 25.0:
                    r = math.radians(pose.theta + a)
                    puntos.append((pose.x + (17 + d) * math.cos(r), pose.y + (17 + d) * math.sin(r)))
            if quieto is None or math.dist(quieto[1:], (pose.x, pose.y)) >= 2.0:
                quieto = (robot.ahora(), pose.x, pose.y)
            atascado = not ARGS.con_ir and robot.ahora() - quieto[0] > 2.0
            if robot.choque or atascado:
                if atascado:
                    print("No avanzo (empujando la pared): lo cuento como choque.")
                choques.append([round(pose.x, 1), round(pose.y, 1), round(pose.theta, 1)])
                await robot.parar()
                await robot.avanzar(-4 if ARGS.con_ir else -5)
                await robot.girar(25)
                robot.limpiar_eventos()
                quieto = None
                if not ARGS.con_ir:
                    seguidor.tocado()
                    if enganche is None:
                        enganche = (pose.x, pose.y)
                print(f"Choque {len(choques)}: me separo y sigo.")
                continue
            if ARGS.salida > 0 and recorrido > 500.0 and pose.x < 15.0 and pose.y > 10.0 and math.hypot(pose.x, pose.y) < ZONA_BASE_CM:
                print("Llego otra vez a la zona de la base: paro aquí para no chocar con ella. Vuelta completa.")
                break
            if meta and recorrido > 50.0 and math.dist(meta, (pose.x, pose.y)) < 25.0:
                print("He llegado al primer choque de la vuelta anterior: vuelta completa.")
                break
            if not meta and enganche and desde_enganche > 300.0 and math.dist(enganche, (pose.x, pose.y)) < 25.0:
                print("He vuelto al punto donde empecé a seguir la pared: vuelta completa.")
                break
            if robot.ahora() - guardado > 20.0:
                guardado = robot.ahora()
                FICHERO_DATOS.with_name("bordes_en_curso.json").write_text(json.dumps(
                    {"fecha": time.strftime("%Y-%m-%d %H:%M"), "distancia_cm": ARGS.distancia,
                     "muestras": muestras, "choques": choques}), encoding="utf-8")
            v, w = seguidor.mando(ir, pose.theta)
            if enganche is None and seguidor.estado == "pared":
                enganche = (pose.x, pose.y)
            await robot.velocidades(v, w)
            await vista.actualizar(robot.ahora(), camino=camino[::3], puntos=puntos[::2],
                                   robot=(pose.x, pose.y, pose.theta))
            vista.tecla()
            await robot.esperar(config.PERIODO_CONTROL_S)
    finally:
        await robot.parar()
        await vista.actualizar(robot.ahora(), forzar=True, camino=camino, puntos=puntos)
        copia = guardar(muestras, choques, ARGS.distancia, vista.imagen)
        print(f"Recorrido: {recorrido / 100:.1f} m en {robot.ahora() - inicio:.0f} s · {len(choques)} roces · "
              f"datos guardados en {copia} (y su .png)")
        vista.cerrar()


if __name__ == "__main__":
    modo_sin_portatil()
    config.DECELERACION_MAX_CM_S2 = 200.0
    config.ACELERACION_MAX_CM_S2 = 40.0
    con_robot(prueba)
