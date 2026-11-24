"""P12 · Ruta guiada: el robot se mueve con órdenes sencillas (girar 90° y avanzar recto hasta notar una pared) y
apunta las coordenadas de las salas. Sirve para conocer el circuito real sin medirlo a mano.

    Salir de la base (ya incluye girar 180° y quedar mirando a la sala) → «inicio».
    Derecha y recto hasta pared · izquierda y recto hasta pared → «Sala de los dinosaurios».
    Volver por el mismo camino a «inicio» y mirar como al salir.
    Recto hasta pared · izquierda hasta pared · derecha hasta pared · derecha hasta pared → «Sala de Da Vinci».
    Con --tramo completo, además vuelve a la base con el piloto (robot/piloto.py) y se acopla.

Se ve en directo en una ventana y en http://<ip del portátil>:8001. Al acabar guarda los puntos en
datos/recorridos/puntos_salas.json y el camino dibujado sobre el plano.

    python -m laboratorio.p12_ruta_guiada
    python -m laboratorio.p12_ruta_guiada --tramo davinci    solo de la base a la sala de Da Vinci
    python -m laboratorio.p12_ruta_guiada --con-portatil      con el portátil encima: más margen
    python -m laboratorio.p12_ruta_guiada --tramo completo --sin-ventana   dinosaurios, Da Vinci y vuelta a la base
 que empezar ACOPLADO en la base: si no, el (0, 0) y el rumbo salen mal y todo el plano queda girado (24/11: fue la sala de los dinosaurios creyendo que iba a Da Vinci). Si la carpeta tiene tildes o «º», usar --sin-ventana: OpenCV abre imágenes en esas rutas. Para pararlo en cualquier momento: levantarlo del suelo.
"""
import argparse
import asyncio
import csv
import json
import math
import time

import cv2

import config
from laboratorio.comun import con_robot, modo_sin_portatil
from laboratorio.en_directo import servir_imagen
from laboratorio.plano_circuito import dibujar
from mapa.localizador import Localizador
from nucleo.geometria import normalizar_angulo
from nucleo.tipos import Pose
from robot import piloto
from robot.base import ANGULOS_IR

VELOCIDAD_CM_S = 12.0
VELOCIDAD_CERCA_CM_S = 6.0
FRENAR_A_CM = 30.0
PARAR_A_CM = 10.0
ALCANCE_FIABLE_CM = 30.0
LADO_MINIMO_CM = 5.0
# Vuelta de Da Vinci a la base: después de subir y volver por arriba, en diagonal por debajo del cubo de agua
# (95, 50), que los IR casi no ven, hasta un punto de espera a ~1,5 m de la base. Desde ahí se acopla: la orden de
# acoplarse del Create 3 funciona desde lejos y de frente, pero falla si empieza cerca y de lado (24/11).
VUELTA_BASE = [(130.0, -20.0), (100.0, -15.0)]
INTENTOS_ACOPLAR = 3
RETROCESO_REINTENTO_CM = 30.0
# Vuelta de Da Vinci a la base: después de subir y volver por arriba, en diagonal por debajo del cubo de agua
# (95, 50), que los IR casi no ven, hasta un punto de espera a ~1,5 m de la base. Desde ahí se acopla: la orden de
# acoplarse del Create 3 funciona desde lejos y de frente, pero falla si empieza cerca y de lado (24/11). = [(130.0, -20.0), (100.0, -15.0)] = 3 = 30.0
TRAMO_MAXIMO_CM = 700.0

INICIO = [("salir",), ("apuntar", "inicio")]
DINOSAURIOS = [
    ("girar", -90), ("hasta_pared",),
    ("girar", 90), ("hasta_pared",),
    ("apuntar", "Sala de los dinosaurios"),
]
DA_VINCI = [
    ("hasta_pared",),
    ("retroceder", 40),
    ("girar", 90), ("hasta_pared",), ("acercarse", 0), ("retroceder", 7),
    ("girar", -90), ("hasta_pared",), ("acercarse", 8),
    ("girar", -90), ("hasta_pared", "derecha"),
    ("apuntar", "Sala de Da Vinci"),
]
"""En la pared de arriba (la del aula, de madera brillante: los IR no miden bien la distancia) la toca despacio con el
parachoques y retrocede hasta quedar a unos 10 cm. Así va hacia la derecha por el medio del hueco entre esa pared y la
caja de la punta de NIRYO (24/11: pegado a la pared la rozó en x = 323; a 20 cm, a la vuelta tiró la caja).
Antes de bajar a Da Vinci se pega a la pared del fondo (8 cm): a la derecha de la bajada hay algo dentro de la
sala y, si se queda unos centímetros más lejos de la pared, lo roza (24/11: se paró en x = 349 en vez de 356 y chocó)."""
DA_VINCI_DESDE_SU_PARED = [
    ("fijar", 255, -22, -92),
    ("girar", -90), ("avanzar", 40),
    ("girar", -90), ("hasta_pared",),
    ("girar", -90), ("hasta_pared",),
    ("girar", -90), ("hasta_pared",),
    ("apuntar", "Sala de Da Vinci"),
]
"""Para seguir sin volver a la base: el robot está junto a la pared de Da Vinci, mirando a la pared de abajo."""
RUTAS = {
    "todo": INICIO + DINOSAURIOS + [("volver", "inicio")] + DA_VINCI,
    "dinosaurios": INICIO + DINOSAURIOS,
    "davinci": INICIO + DA_VINCI,
    "davinci-aqui": DA_VINCI_DESDE_SU_PARED,
    "completo": INICIO + DINOSAURIOS + [("volver", "inicio")] + DA_VINCI + [("volver_base",)],
}
"""Al llegar a la pared de Da Vinci retrocede 40 cm antes de subir: en el extremo de esa pared hay una caja."""


def argumentos():
    p = argparse.ArgumentParser()
    p.add_argument("--con-portatil", action="store_true", help="con el portátil encima: más margen")
    p.add_argument("--sin-ventana", action="store_true", help="no abre la ventana del mapa en directo")
    p.add_argument("--tramo", choices=sorted(RUTAS), default="todo", help="toda la ruta o solo una sala")
    return p.parse_args()


ARGS = argumentos()


class Guiado:
    def __init__(self, robot, museo):
        self.robot = robot
        self.museo = museo
        self.localizador = Localizador()
        self.camino, self.puntos_pared = [], []
        self.marcas = {}
        self.ida = []
        self.imagen = config.DATOS / "recorridos" / "mapa_en_directo.png"
        self.ultimo_dibujo = -1e9

    async def pose(self):
        pose = self.localizador.a_mapa(await self.robot.leer_pose())
        if not self.camino or math.dist(self.camino[-1], (pose.x, pose.y)) > 2.0:
            self.camino.append((round(pose.x, 1), round(pose.y, 1)))
        return pose

    async def ir(self, pose):
        """IR fiables, apuntando como pared lo que ven, y actualiza la vista en directo cada 2 s."""
        ir = [d if d <= ALCANCE_FIABLE_CM else math.inf for d in await self.robot.leer_ir()]
        for angulo, d in zip(ANGULOS_IR, ir):
            if not math.isinf(d):
                rumbo = math.radians(pose.theta + angulo)
                alcance = config.RADIO_ROBOT_CM + d
                self.puntos_pared.append((round(pose.x + alcance * math.cos(rumbo), 1),
                                          round(pose.y + alcance * math.sin(rumbo), 1)))
        await self.dibujar()
        return ir

    async def dibujar(self, forzar=False):
        if not forzar and self.robot.ahora() - self.ultimo_dibujo < 2.0:
            if not ARGS.sin_ventana:
                cv2.waitKey(1)
            return
        self.ultimo_dibujo = self.robot.ahora()
        await asyncio.to_thread(dibujar, self.museo, self.imagen, list(self.camino), "Ruta guiada · en directo",
                                list(self.puntos_pared))
        if not ARGS.sin_ventana:
            cv2.imshow("Ruta guiada en directo (robot vigilante)", cv2.imread(str(self.imagen)))
            cv2.waitKey(1)

    async def salir(self):
        if await self.robot.acoplado():
            print("Salgo de la base.")
            await self.robot.desacoplar()
        self.localizador.fijar(await self.robot.leer_pose(), Pose(0.0, 0.0, 0.0))

    async def girar(self, grados):
        print(f"Giro {abs(grados)}° a la {'izquierda' if grados > 0 else 'derecha'}.")
        await self.robot.girar(grados)

    async def hasta_pared(self, vigilar=None):
        """Recto, manteniendo el rumbo, hasta que los IR de delante ven pared a PARAR_A_CM (o choca).

        Con vigilar = "izquierda" o "derecha", también para si algo de ese lado queda a menos de LADO_MINIMO_CM: los
        IR de delante no ven lo que roza por un costado.
        """
        rumbo = (await self.pose()).theta
        inicio = await self.pose()
        self.robot.limpiar_eventos()
        lado = {"izquierda": 1.0, "derecha": -1.0}.get(vigilar)
        while True:
            pose = await self.pose()
            ir = await self.ir(pose)
            delante = min(d for a, d in zip(ANGULOS_IR, ir) if abs(a) <= 25.0)
            costado = min((d for a, d in zip(ANGULOS_IR, ir) if lado and a * lado >= 50.0), default=math.inf)
            recorrido = math.dist((inicio.x, inicio.y), (pose.x, pose.y))
            if costado < LADO_MINIMO_CM:
                print(f"  Algo a {costado:.0f} cm por la {vigilar}: paro.")
                break
            if self.robot.choque or self.robot.levantado or delante <= PARAR_A_CM or recorrido > TRAMO_MAXIMO_CM:
                break
            v = VELOCIDAD_CERCA_CM_S if delante < FRENAR_A_CM else VELOCIDAD_CM_S
            w = max(-20.0, min(20.0, 2.0 * normalizar_angulo(rumbo - pose.theta)))
            await self.robot.velocidades(v, w)
            await self.robot.esperar(config.PERIODO_CONTROL_S)
        await self.robot.parar()
        motivo = "choque" if self.robot.choque else ("tramo máximo" if recorrido > TRAMO_MAXIMO_CM else "pared")
        if self.robot.choque:
            await self.robot.avanzar(-5)
            self.robot.limpiar_eventos()
        pose = await self.pose()
        self.ida.append((pose.x, pose.y))
        print(f"Recto hasta pared: {recorrido:.0f} cm ({motivo}) · estoy en ({pose.x:.0f}, {pose.y:.0f})")
        if motivo == "pared":
            await self.cuadrarse()

    async def cuadrarse(self):
        """Se pone de frente a la pared que tiene delante, igualando los IR de +25° y -25°.

        Las paredes del circuito son rectas y en ángulo recto: así se corrige el rumbo del mapa al múltiplo de 90° más
        cercano y no se arrastra la desviación de un giro a otro.
        """
        for _ in range(12):
            ir = await self.robot.leer_ir()
            izquierda, derecha = ir[ANGULOS_IR.index(25.0)], ir[ANGULOS_IR.index(-25.0)]
            if math.isinf(izquierda) or math.isinf(derecha):
                return
            if abs(izquierda - derecha) < 1.5:
                break
            await self.robot.girar(-3.0 if izquierda > derecha else 3.0)
        odo = await self.robot.leer_pose()
        pose = self.localizador.a_mapa(odo)
        recto = round(pose.theta / 90.0) * 90.0
        if abs(normalizar_angulo(recto - pose.theta)) <= 20.0:
            self.localizador.fijar(odo, Pose(pose.x, pose.y, recto))
            print(f"  Me cuadro con la pared: rumbo {pose.theta:+.0f}° → {recto:+.0f}°")

    async def fijar(self, x, y, theta):
        """Empieza donde está, diciéndole en qué punto del plano está (sin salir de la base)."""
        self.localizador.fijar(await self.robot.leer_pose(), Pose(float(x), float(y), float(theta)))
        self.ida = [(x, y)]
        print(f"Empiezo aquí: ({x}, {y}), mirando a {theta}°.")

    async def avanzar(self, cm):
        print(f"Avanzo {cm} cm.")
        await self.robot.avanzar(cm)
        pose = await self.pose()
        self.ida.append((pose.x, pose.y))

    async def acercarse(self, cm):
        """Avanza despacio hasta tener la pared de delante a `cm` (o tocarla) y apunta ahí el punto de paso."""
        self.robot.limpiar_eventos()
        for _ in range(200):
            ir = await self.ir(await self.pose())
            delante = min(d for a, d in zip(ANGULOS_IR, ir) if abs(a) <= 25.0)
            if self.robot.choque or self.robot.levantado or delante <= cm:
                break
            await self.robot.velocidades(4.0, 0.0)
            await self.robot.esperar(config.PERIODO_CONTROL_S)
        await self.robot.parar()
        if self.robot.choque:
            await self.robot.avanzar(-3)
            self.robot.limpiar_eventos()
        pose = await self.pose()
        if self.ida:
            self.ida[-1] = (pose.x, pose.y)
        print(f"Me acerco a la pared: estoy en ({pose.x:.0f}, {pose.y:.0f})")

    async def retroceder(self, cm):
        print(f"Retrocedo {cm} cm.")
        await self.robot.avanzar(-cm)
        pose = await self.pose()
        if self.ida:
            self.ida[-1] = (pose.x, pose.y)

    async def apuntar(self, nombre):
        pose = await self.pose()
        self.marcas[nombre] = {"x": round(pose.x, 1), "y": round(pose.y, 1), "theta": round(pose.theta, 1)}
        if nombre == "inicio":
            self.ida = [(pose.x, pose.y)]
        print(f"★ {nombre}: x = {pose.x:.0f} cm, y = {pose.y:.0f} cm, rumbo {pose.theta:+.0f}°")

    async def volver(self, nombre):
        """Vuelve por los mismos puntos (al revés) hasta la marca y se pone mirando como estaba allí."""
        print(f"Vuelvo por el mismo camino a «{nombre}».")
        for x, y in reversed(self.ida[:-1]):
            resultado = await piloto.ir_a(self.robot, self.localizador, x, y, tolerancia=10.0)
            pose = await self.pose()
            print(f"  → ({x:.0f}, {y:.0f}): {resultado} · estoy en ({pose.x:.0f}, {pose.y:.0f})")
        await piloto.orientar(self.robot, self.localizador, self.marcas[nombre]["theta"])
        self.ida = [(self.marcas[nombre]["x"], self.marcas[nombre]["y"])]

    async def volver_base(self):
        """Desde la sala de Da Vinci: sube y vuelve por arriba por los puntos de la ida, baja por debajo del cubo hasta
        el punto de espera y se acopla, reintentando desde un poco más lejos si no lo consigue."""
        print("Vuelvo a la base.")
        puntos = list(reversed(self.ida[:-1]))[:2] + VUELTA_BASE
        for x, y in puntos:
            resultado = await piloto.ir_a(self.robot, self.localizador, x, y, tolerancia=10.0)
            pose = await self.pose()
            await self.dibujar(forzar=True)
            print(f"  → ({x:.0f}, {y:.0f}): {resultado} · estoy en ({pose.x:.0f}, {pose.y:.0f})")
            if resultado != piloto.OK:
                print("  No sigo: no he llegado a ese punto.")
                return
        bx, by = self.museo.get("base", (-45.0, 0.0))
        await piloto.mirar_a(self.robot, self.localizador, bx, by)
        for intento in range(1, INTENTOS_ACOPLAR + 1):
            acoplado = await self.robot.acoplar()
            print(f"  Intento {intento} de acoplarme: {'sí' if acoplado else 'no'}")
            if acoplado:
                return
            if intento < INTENTOS_ACOPLAR:
                await self.robot.avanzar(-RETROCESO_REINTENTO_CM)

    def guardar(self):
        carpeta = config.DATOS / "recorridos"
        carpeta.mkdir(parents=True, exist_ok=True)
        fichero = carpeta / "puntos_salas.json"
        anteriores = json.loads(fichero.read_text(encoding="utf-8")) if fichero.exists() else {}
        anteriores.update(self.marcas)
        fichero.write_text(json.dumps(anteriores, ensure_ascii=False, indent=2), encoding="utf-8")
        nombre = f"ruta_guiada_{time.strftime('%H%M%S')}"
        with open(carpeta / f"{nombre}.csv", "w", newline="", encoding="utf-8") as f:
            escritor = csv.writer(f)
            escritor.writerow(["tipo", "x", "y"])
            escritor.writerows([("camino", x, y) for x, y in self.camino] +
                               [("pared", x, y) for x, y in self.puntos_pared])
        return dibujar(self.museo, carpeta / f"{nombre}.png", self.camino, "Ruta guiada", self.puntos_pared)


async def prueba(robot):
    museo = json.loads(config.FICHERO_MUSEO.read_text(encoding="utf-8"))
    guiado = Guiado(robot, museo)
    print(f"Batería: {await robot.bateria()} %")
    dibujar(museo, guiado.imagen, None, "Ruta guiada · en directo")
    print(f"En directo para el equipo (misma wifi): {servir_imagen(guiado.imagen)}")
    try:
        for paso in RUTAS[ARGS.tramo]:
            if robot.levantado:
                print("Me han levantado: paro.")
                break
            await getattr(guiado, paso[0])(*paso[1:])
    finally:
        await robot.parar()
        await guiado.dibujar(forzar=True)
        print("Puntos apuntados:")
        for nombre, p in guiado.marcas.items():
            print(f"  {nombre}: ({p['x']:.0f}, {p['y']:.0f}) cm, rumbo {p['theta']:+.0f}°")
        print(f"Camino dibujado en {guiado.guardar()}")
        if not ARGS.sin_ventana:
            cv2.destroyAllWindows()


if __name__ == "__main__":
    if not ARGS.con_portatil:
        modo_sin_portatil()
    con_robot(prueba)
