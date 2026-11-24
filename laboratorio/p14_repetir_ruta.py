"""P14 · Repetir la ruta enseñada (rutas/ruta_museo.json): sale de la base, pasa por los mismos puntos, se detiene en
cada sala marcada y vuelve a la base.

Sigue la ruta tal cual se enseñó (no se aparta por las paredes de los lados, así cabe por el pasillo junto al cubo),
pero con los sensores siempre activos por si aparece algo en el camino:
  - algo delante a 12 cm (22 con el portátil encima) → se para y espera hasta 10 s a que se quite;
  - si sigue ahí → se salta los puntos de la ruta que están a menos de 50 cm de él y llega al siguiente punto
    libre con el piloto, que lo esquiva con los IR; si una sala queda tapada, avisa de que no ha podido pasar;
  - si no puede de ninguna forma → vuelve a la base por el mismo camino.

    python -m laboratorio.p14_repetir_ruta
    python -m laboratorio.p14_repetir_ruta --pausa 5        segundos parado en cada sala
    python -m laboratorio.p14_repetir_ruta --con-portatil
"""
import argparse
import json
import math

import config
from laboratorio.comun import con_robot, modo_sin_portatil
from laboratorio.ruta_ensenada import Vista, leer_ruta
from mapa.localizador import Localizador
from nucleo.geometria import normalizar_angulo
from nucleo.tipos import Pose
from robot import piloto
from robot.base import ANGULOS_IR

OK, BLOQUEADO, OBSTACULO = "ok", "bloqueado", "obstaculo"
LEYENDA = ["Repitiendo la ruta enseñada · los sensores siguen activos"]


def argumentos():
    p = argparse.ArgumentParser()
    p.add_argument("--pausa", type=float, default=3.0, help="segundos parado en cada sala marcada")
    p.add_argument("--con-portatil", action="store_true", help="con el portátil encima: más despacio y más margen")
    p.add_argument("--sin-ventana", action="store_true")
    return p.parse_args()


ARGS = argumentos()


class Repeticion:
    def __init__(self, robot, museo, ruta, vista, velocidad, parar_a):
        self.robot = robot
        self.museo = museo
        self.ruta = ruta
        self.vista = vista
        self.velocidad = velocidad
        self.parar_a = parar_a
        self.localizador = Localizador()
        self.camino = []
        self.hechos = []
        self.visitadas = []

    async def pose(self):
        pose = self.localizador.a_mapa(await self.robot.leer_pose())
        if not self.camino or math.dist(self.camino[-1], (pose.x, pose.y)) > 2.0:
            self.camino.append((round(pose.x, 1), round(pose.y, 1)))
        return pose

    def avisar(self, texto):
        print(texto)
        self.vista.mensaje = texto

    async def dibujar(self, forzar=False):
        pose = self.localizador.a_mapa(await self.robot.leer_pose())
        await self.vista.actualizar(
            self.robot.ahora(), forzar, camino=list(self.camino),
            ruta=[(p["x"], p["y"]) for p in self.ruta["puntos"]],
            marcas=[(m["nombre"], m["x"], m["y"]) for m in self.ruta["marcas"]], robot=(pose.x, pose.y, pose.theta))
        self.vista.tecla()

    async def esperar_hueco(self):
        """Algo delante: espera hasta 10 s a que se quite. True si se ha quitado."""
        self.avisar("Hay algo en el camino: espero a que se quite.")
        await self.robot.parar()
        for _ in range(20):
            await self.robot.esperar(0.5)
            await self.dibujar()
            ir = await self.robot.leer_ir()
            if min(d for a, d in zip(ANGULOS_IR, ir) if abs(a) <= 25.0) > self.parar_a + 8.0:
                self.avisar("Se ha quitado: sigo.")
                return True
        return False

    @staticmethod
    def _delante_de(pose, distancia):
        r = math.radians(pose.theta)
        return pose.x + distancia * math.cos(r), pose.y + distancia * math.sin(r)

    async def ir_a(self, x, y, tolerancia=5.0):
        """Va recto al punto siguiendo la ruta (corrige el rumbo hacia él), vigilando delante y el parachoques.

        Devuelve OK, BLOQUEADO o (OBSTACULO, (x, y) del obstáculo) si algo tapa el camino y no se quita en 10 s.
        """
        pose = await self.pose()
        if math.dist((pose.x, pose.y), (x, y)) <= tolerancia:
            return OK
        rumbo = math.degrees(math.atan2(y - pose.y, x - pose.x))
        giro = normalizar_angulo(rumbo - pose.theta)
        if abs(giro) > 4.0:
            await self.robot.girar(giro)
        mejor, empeora = math.inf, 0
        self.robot.limpiar_eventos()
        while True:
            if self.robot.levantado:
                return BLOQUEADO
            pose = await self.pose()
            restante = math.dist((pose.x, pose.y), (x, y))
            if restante <= tolerancia:
                break
            empeora = empeora + 1 if restante > mejor + 1.0 else 0
            mejor = min(mejor, restante)
            if empeora >= 4 and mejor < 20.0:
                break
            ir = await self.robot.leer_ir()
            delante = min(d for a, d in zip(ANGULOS_IR, ir) if abs(a) <= 25.0)
            if self.robot.choque:
                await self.robot.parar()
                await self.robot.avanzar(-5)
                self.robot.limpiar_eventos()
                self.avisar("Choque: retrocedo.")
                return OBSTACULO, self._delante_de(pose, config.RADIO_ROBOT_CM + 10.0)
            if delante <= self.parar_a and delante < restante:
                if await self.esperar_hueco():
                    continue
                return OBSTACULO, self._delante_de(pose, config.RADIO_ROBOT_CM + delante + 10.0)
            rumbo = math.degrees(math.atan2(y - pose.y, x - pose.x))
            w = max(-25.0, min(25.0, 2.5 * normalizar_angulo(rumbo - pose.theta)))
            v = min(self.velocidad, max(4.0, 1.2 * restante))
            if delante < 30.0:
                v = min(v, 6.0)
            await self.robot.velocidades(v, w)
            await self.dibujar()
            await self.robot.esperar(config.PERIODO_CONTROL_S)
        await self.robot.parar()
        return OK

    async def en_marca(self, marca):
        await piloto.orientar(self.robot, self.localizador, marca["theta"])
        pose = await self.pose()
        error = math.dist((pose.x, pose.y), (marca["x"], marca["y"]))
        self.visitadas.append((marca["nombre"], round(error, 1)))
        self.avisar(f"★ {marca['nombre']} (a {error:.0f} cm del punto enseñado). Vigilo {ARGS.pausa:.0f} s.")
        for _ in range(int(ARGS.pausa / 0.5)):
            await self.robot.esperar(0.5)
            await self.dibujar()

    async def seguir(self, objetivos):
        """Recorre los objetivos [(x, y, marca o None)] en orden.

        Si algo tapa la ruta, se salta los puntos que están a menos de 50 cm del obstáculo y llega al siguiente punto
        libre con el piloto, que esquiva con los IR. Devuelve True si llega al final.
        """
        i, desvios = 0, 0
        while i < len(objetivos):
            x, y, marca = objetivos[i]
            resultado = await self.ir_a(x, y)
            if resultado == OK:
                self.hechos.append((x, y))
                if marca:
                    await self.en_marca(marca)
                i += 1
                continue
            if resultado == BLOQUEADO or desvios >= 6:
                return False
            desvios += 1
            _, (ox, oy) = resultado
            j = next((k for k in range(i, len(objetivos)) if math.dist(objetivos[k][:2], (ox, oy)) > 50.0), None)
            if j is None:
                return False
            saltadas = [o[2]["nombre"] for o in objetivos[i:j] if o[2]]
            self.avisar(f"Algo tapa la ruta hacia ({ox:.0f}, {oy:.0f}): lo esquivo hasta el siguiente punto libre.")
            if saltadas:
                self.avisar(f"No puedo pasar por: {', '.join(saltadas)}.")
            if await piloto.ir_a(self.robot, self.localizador, objetivos[j][0], objetivos[j][1],
                                 tolerancia=10.0) != piloto.OK:
                return False
            self.robot.limpiar_eventos()
            i = j
        return True

    async def ejecutar(self):
        if await self.robot.acoplado():
            print("Salgo de la base.")
            await self.robot.desacoplar()
        self.localizador.fijar(await self.robot.leer_pose(), Pose(0.0, 0.0, 0.0))
        self.hechos = [(0.0, 0.0)]
        marcas = {m["indice"]: m for m in self.ruta["marcas"]}
        puntos = self.ruta["puntos"]
        objetivos, ultimo = [], (0.0, 0.0)
        for i, punto in enumerate(puntos):
            if i in marcas or i == len(puntos) - 1 or math.dist((punto["x"], punto["y"]), ultimo) >= 3.0:
                objetivos.append((punto["x"], punto["y"], marcas.get(i)))
                ultimo = (punto["x"], punto["y"])
        if not await self.seguir(objetivos):
            self.avisar("No puedo seguir: vuelvo a la base por el mismo camino.")
            vuelta = [(x, y, None) for x, y in reversed(self.hechos[:-1])]
            if not await self.seguir(vuelta):
                self.avisar("Tampoco puedo volver: me quedo aquí.")
                return False
            return await self.robot.acoplar()
        if self.ruta.get("final") == "base":
            self.avisar("Ruta terminada: me acoplo a la base.")
            self.avisar("Acoplado." if await self.robot.acoplar() else "NO me he podido acoplar.")
        else:
            self.avisar("Ruta terminada.")
        return True


async def prueba(robot):
    ruta = leer_ruta()
    if not ruta:
        print("No hay ruta enseñada: primero python -m laboratorio.p13_ensenar_ruta")
        return
    museo = json.loads(config.FICHERO_MUSEO.read_text(encoding="utf-8"))
    vista = Vista(museo, "Repetir la ruta · en directo", LEYENDA, ventana=not ARGS.sin_ventana)
    print(f"Batería: {await robot.bateria()} % · ruta del {ruta['creada']} con {len(ruta['puntos'])} puntos · "
          f"en directo: {vista.url}")
    r = Repeticion(robot, museo, ruta, vista, 8.0 if ARGS.con_portatil else 15.0, 22.0 if ARGS.con_portatil else 12.0)
    try:
        await r.ejecutar()
    finally:
        await robot.parar()
        await r.dibujar(forzar=True)
        for nombre, error in r.visitadas:
            print(f"  {nombre}: a {error} cm del punto enseñado")
        vista.cerrar()


if __name__ == "__main__":
    if not ARGS.con_portatil:
        modo_sin_portatil()
    con_robot(prueba)
