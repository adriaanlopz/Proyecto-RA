"""P13 · Enseñar la ruta: llevas el robot con el teclado y marcas cada sala. Se guarda en rutas/ruta_museo.json.

Empieza en la base (sale solo). Haz clic en la ventana del plano para que reciba las teclas:

    W o ↑   avanzar recto (sigue hasta ESPACIO o hasta ver algo a 12 cm)
    ESPACIO parar
    S o ↓   retroceder 10 cm
    A o ←   girar 15° a la izquierda       D o →   girar 15° a la derecha
    Q       girar 5° a la izquierda        E       girar 5° a la derecha
    1       marcar «Sala de los dinosaurios»
    2       marcar «Sala de Da Vinci»
    3       marcar «Punto de recalibrado»
    B       volver a la base (se acopla solo) y guardar la ruta
    G       guardar la ruta sin acoplar
    X o Esc salir sin guardar

Los sensores siguen activos: si al avanzar ve algo a 12 cm o choca, se para solo.

    python -m field_tests.p13_ensenar_ruta
    python -m field_tests.p13_ensenar_ruta --con-portatil
"""
import argparse
import json
import math

import config
from field_tests.comun import con_robot, modo_sin_portatil
from field_tests.ruta_ensenada import Vista, guardar_ruta
from mapa.localizador import Localizador
from nucleo.geometria import normalizar_angulo
from nucleo.tipos import Pose
from robot.base import ANGULOS_IR

MARCAS = {"1": "Sala de los dinosaurios", "2": "Sala de Da Vinci", "3": "Punto de recalibrado"}
ARRIBA, ABAJO, IZQUIERDA, DERECHA = 2490368, 2621440, 2424832, 2555904
LEYENDA = [
    "W/flecha arriba: avanzar · ESPACIO: parar · S/flecha abajo: atrás 10 cm",
    "A/D o flechas: girar 15° · Q/E: girar 5°",
    "1: dinosaurios · 2: Da Vinci · 3: recalibrado · B: base y guardar · G: guardar · X: salir",
]


def argumentos():
    p = argparse.ArgumentParser()
    p.add_argument("--con-portatil", action="store_true", help="con el portátil encima: más despacio y más margen")
    p.add_argument("--sin-ventana", action="store_true")
    return p.parse_args()


ARGS = argumentos()


def orden_de(tecla):
    """Traduce una tecla (cv2.waitKeyEx) a una orden, o None."""
    if tecla in (ARRIBA,) or tecla in (ord("w"), ord("W")):
        return ("avanzar",)
    if tecla in (ABAJO,) or tecla in (ord("s"), ord("S")):
        return ("atras",)
    if tecla in (IZQUIERDA,) or tecla in (ord("a"), ord("A")):
        return ("girar", 15.0)
    if tecla in (DERECHA,) or tecla in (ord("d"), ord("D")):
        return ("girar", -15.0)
    if tecla in (ord("q"), ord("Q")):
        return ("girar", 5.0)
    if tecla in (ord("e"), ord("E")):
        return ("girar", -5.0)
    if tecla == ord(" "):
        return ("parar",)
    if 0 <= tecla < 256 and chr(tecla) in MARCAS:
        return ("marcar", MARCAS[chr(tecla)])
    if tecla in (ord("b"), ord("B")):
        return ("base",)
    if tecla in (ord("g"), ord("G")):
        return ("guardar",)
    if tecla in (ord("x"), ord("X"), 27):
        return ("salir",)
    return None


class Ensenanza:
    def __init__(self, robot, museo, vista, velocidad, parar_a):
        self.robot = robot
        self.museo = museo
        self.vista = vista
        self.velocidad = velocidad
        self.parar_a = parar_a
        self.localizador = Localizador()
        self.puntos, self.marcas, self.camino = [], [], []
        self.avanzando = False
        self.rumbo = 0.0
        self.terminado = False
        self.guardada = None

    async def pose(self):
        pose = self.localizador.a_mapa(await self.robot.leer_pose())
        if not self.camino or math.dist(self.camino[-1], (pose.x, pose.y)) > 2.0:
            self.camino.append((round(pose.x, 1), round(pose.y, 1)))
        return pose

    def avisar(self, texto):
        print(texto)
        self.vista.mensaje = texto

    async def apuntar(self):
        pose = await self.pose()
        if not self.puntos or math.dist(self.puntos[-1][:2], (pose.x, pose.y)) >= 3.0 or \
                abs(normalizar_angulo(pose.theta - self.puntos[-1][2])) >= 3.0:
            self.puntos.append((pose.x, pose.y, pose.theta))
        return pose

    async def empezar(self):
        if await self.robot.acoplado():
            print("Salgo de la base.")
            await self.robot.desacoplar()
        self.localizador.fijar(await self.robot.leer_pose(), Pose(0.0, 0.0, 0.0))
        await self.apuntar()
        self.avisar("Listo: lleva el robot con las teclas (haz clic en la ventana).")

    async def parar(self):
        self.avanzando = False
        await self.robot.parar()
        await self.apuntar()

    async def orden(self, orden):
        nombre = orden[0]
        if nombre == "avanzar":
            self.avanzando = True
            self.rumbo = (await self.pose()).theta
            self.robot.limpiar_eventos()
            self.avisar("Avanzo (ESPACIO para parar).")
        elif nombre == "parar":
            await self.parar()
            self.avisar("Parado.")
        elif nombre == "atras":
            await self.parar()
            await self.robot.avanzar(-10)
            await self.apuntar()
            self.avisar("Atrás 10 cm.")
        elif nombre == "girar":
            await self.parar()
            await self.robot.girar(orden[1])
            await self.apuntar()
            self.avisar(f"Giro {abs(orden[1]):.0f}° a la {'izquierda' if orden[1] > 0 else 'derecha'}.")
        elif nombre == "marcar":
            await self.parar()
            pose = await self.pose()
            self.puntos.append((pose.x, pose.y, pose.theta))
            self.marcas = [m for m in self.marcas if m["nombre"] != orden[1]]
            self.marcas.append({"nombre": orden[1], "indice": len(self.puntos) - 1, "x": round(pose.x, 1),
                                "y": round(pose.y, 1), "theta": round(pose.theta, 1)})
            self.avisar(f"★ {orden[1]} marcada en ({pose.x:.0f}, {pose.y:.0f}).")
        elif nombre == "base":
            await self.parar()
            self.avisar("Vuelvo a la base y guardo la ruta...")
            acoplado = await self.robot.acoplar()
            self.guardada = guardar_ruta(self.puntos, self.marcas, "base" if acoplado else "sin acoplar")
            self.avisar(f"{'Acoplado' if acoplado else 'NO me he acoplado'}. Ruta guardada en {self.guardada.name}.")
            self.terminado = True
        elif nombre == "guardar":
            await self.parar()
            self.guardada = guardar_ruta(self.puntos, self.marcas, "sin acoplar")
            self.avisar(f"Ruta guardada en {self.guardada.name}.")
            self.terminado = True
        elif nombre == "salir":
            await self.parar()
            self.avisar("Salgo sin guardar.")
            self.terminado = True

    async def paso(self):
        """Mientras avanza: mantiene el rumbo, vigila los sensores y apunta un punto cada 20 cm."""
        if not self.avanzando:
            return
        pose = await self.pose()
        ir = await self.robot.leer_ir()
        delante = min(d for a, d in zip(ANGULOS_IR, ir) if abs(a) <= 25.0)
        if self.robot.choque:
            await self.parar()
            await self.robot.avanzar(-5)
            self.robot.limpiar_eventos()
            self.avisar("Choque: paro y retrocedo 5 cm.")
            return
        if delante <= self.parar_a:
            await self.parar()
            self.avisar(f"Hay algo delante a {delante:.0f} cm: paro.")
            return
        v = self.velocidad if delante > 30.0 else max(4.0, self.velocidad * 0.5)
        w = max(-20.0, min(20.0, 2.0 * normalizar_angulo(self.rumbo - pose.theta)))
        await self.robot.velocidades(v, w)
        if math.dist(self.puntos[-1][:2], (pose.x, pose.y)) >= 20.0:
            self.puntos.append((pose.x, pose.y, pose.theta))

    async def capas(self):
        pose = await self.pose()
        return {"camino": list(self.camino), "ruta": [p[:2] for p in self.puntos],
                "marcas": [(m["nombre"], m["x"], m["y"]) for m in self.marcas], "robot": (pose.x, pose.y, pose.theta)}


async def ensenar(robot, leer_tecla=None, ventana=True):
    museo = json.loads(config.FICHERO_MUSEO.read_text(encoding="utf-8"))
    con_portatil = ARGS.con_portatil
    vista = Vista(museo, "Enseñar la ruta · en directo", LEYENDA, ventana=ventana)
    print(f"Batería: {await robot.bateria()} % · en directo: {vista.url}")
    e = Ensenanza(robot, museo, vista, 8.0 if con_portatil else 12.0, 22.0 if con_portatil else 12.0)
    leer_tecla = leer_tecla or vista.tecla
    try:
        await e.empezar()
        while not e.terminado:
            if robot.levantado:
                e.avisar("Me han levantado: paro.")
                await e.parar()
                robot.limpiar_eventos()
            tecla = leer_tecla()
            orden = orden_de(tecla) if tecla is not None and tecla >= 0 else None
            if orden:
                await e.orden(orden)
            await e.paso()
            await vista.actualizar(robot.ahora(), **(await e.capas()))
            await robot.esperar(0.05)
    finally:
        await robot.parar()
        await vista.actualizar(robot.ahora(), forzar=True, **(await e.capas()))
        print(f"{len(e.puntos)} puntos · marcas: {', '.join(m['nombre'] for m in e.marcas) or 'ninguna'}")
        vista.cerrar()
    return e


async def prueba(robot):
    await ensenar(robot, ventana=not ARGS.sin_ventana)


if __name__ == "__main__":
    if not ARGS.con_portatil:
        modo_sin_portatil()
    con_robot(prueba)
