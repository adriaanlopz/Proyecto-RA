"""P17 · Vigilar las salas con el plano: sale de la base, va al centro de cada sala por el camino más seguro (A* lejos
de las paredes, sin seguir los bordes), vigila y vuelve a la base.

  - Vigilar: en el centro de cada sala gira 360° despacio y espera --pausa s (aquí irá la cámara con el portátil encima).
  - Control como P16 (validado): posición corregida con los IR frente a paredes del plano, escudo de IR a 4 cm,
    retraso del Bluetooth compensado.
  - Obstáculo nuevo (algo delante que el plano no tiene, o el parachoques): para, retrocede, lo apunta en el plano y
    busca otro camino. Si no hay camino a una sala, la salta y lo dice; al final vuelve a la base y se acopla.
  - Se ve en directo y guarda los datos cada 20 s y al final (datos/recorridos/vigilancia_*.json).

    python -m field_tests.p17_vigilar_salas
    python -m field_tests.p17_vigilar_salas --velocidad 15 --pausa 5
"""
import argparse
import asyncio
import json
import math
import time

import config
from field_tests.comun import con_robot, modo_sin_portatil
from field_tests.navegacion import Planificador, correccion_ir, paredes_con_base, rayo, salida_de
from field_tests.ruta_ensenada import Vista
from mapa.localizador import Localizador
from nucleo.geometria import normalizar_angulo, punto_visto_en_mapa
from nucleo.tipos import Pose

FRENADA_CM_S2 = 70.0
UMBRAL_OBSTACULO_CM = 12.0  # los IR dan 16-28 cm de ruido en zonas con luz (Da Vinci, 27/11)
ESCUDO_CM = 8.0
VELOCIDAD_PERSECUCION = 30.0  # la máxima del robot
VELOCIDAD_GIRO_PERSECUCION = 120.0
DISTANCIA_ALCANCE_CM = 80.0  # para al tener al intruso a esta distancia de la cámara
TIEMPO_PERSECUCION_S = 45.0
VELOCIDAD_CERCA_PARED = 18.0  # a menos de 15 cm de una pared (salidas de las salas)
VELOCIDAD_PASO_ESTRECHO = 8.0  # entrada de los dinosaurios y paso de Da Vinci: justos con el portátil
DISTANCIA_ESPERA_CM = 96.0  # delante de la base; la orden de acoplar falla si empieza cerca (notas de P12)
CARPETA = config.DATOS / "recorridos"
RONDA_POR_DEFECTO = ["Sala de los dinosaurios", "Sala de Da Vinci"]


def argumentos():
    p = argparse.ArgumentParser()
    p.add_argument("--velocidad", type=float, default=None, help="cm/s en las rectas (30, la máxima)")
    p.add_argument("--con-portatil", action="store_true", help="con el portátil encima: más sitio, más despacio")
    p.add_argument("--sobresale", type=float, default=6.0,
                   help="cm que sobresalen las esquinas del portátil (MSI Katana 15 en el soporte: 5-6 cm)")
    p.add_argument("--holgura", type=float, default=None, help="cm entre el robot y la pared en el camino (6; 2 con el portátil)")
    p.add_argument("--pausa", type=float, default=3.0, help="segundos vigilando en cada sala, además del giro")
    p.add_argument("--sin-salida", action="store_true", help="no sale de la base: empieza en (0, 0)")
    p.add_argument("--sin-acoplar", action="store_true", help="al volver se queda delante de la base")
    p.add_argument("--camara", action="store_true", help="vigila con la cámara en cada sala (portátil encima)")
    p.add_argument("--memorizar", action="store_true", help="con --camara: esta ronda es la primera (referencia)")
    p.add_argument("--sin-perseguir", action="store_true",
                   help="con --camara: no persigue a los intrusos (por defecto sí, a toda velocidad)")
    p.add_argument("--telegram", action="store_true",
                   help="con --camara: manda los avisos por Telegram al acabar la ronda (ya acoplado)")
    p.add_argument("--telegram-al-momento", action="store_true",
                   help="los avisos de Telegram, en cuanto se ven (puede cortar el Bluetooth)")
    p.add_argument("--sin-visor3d", action="store_true", help="no abre el visor 3D (gemelo) en el puerto 8000")
    p.add_argument("--sin-ventana", action="store_true")
    return p.parse_args()


ARGS = argumentos()
EXTRA_CM = ARGS.sobresale if ARGS.con_portatil else 0.0
if ARGS.holgura is None:
    ARGS.holgura = 2.0 if ARGS.con_portatil else 6.0
if ARGS.velocidad is None:
    ARGS.velocidad = 30.0  # la máxima del robot; frena sola cerca de paredes y en pasos justos (30/11)


class Mision:
    def __init__(self, robot, museo):
        self.robot = robot
        self.camara = None
        self.museo = museo
        self.paredes = paredes_con_base(museo)
        self.plan = Planificador(self.paredes, config.RADIO_ROBOT_CM + EXTRA_CM + ARGS.holgura,
                                 museo.get("margenes_extra", []), radio=config.RADIO_ROBOT_CM + EXTRA_CM)
        self.ronda = museo.get("ronda_vigilancia", RONDA_POR_DEFECTO)
        self.loc = Localizador()
        self.g3d = None
        self.estado = "Saliendo de la base"
        if not ARGS.sin_visor3d:
            from field_tests.gemelo_directo import GemeloDirecto
            self.g3d = GemeloDirecto(museo)
        self.vista = Vista(museo, "Vigilancia de las salas · en directo", ["Va a cada sala por el plano"],
                           ventana=not ARGS.sin_ventana)
        self.camino, self.muestras, self.eventos = [], [], []
        self.ruta = []
        self.dibujo = None
        self.inicio = self.guardado = 0.0
        self.v_ant = self.w_ant = 0.0
        self.anterior = None
        self.nombre = f"vigilancia_{time.strftime('%Y%m%d_%H%M%S')}.json"

    def avisar(self, texto):
        print(texto)
        if self.g3d:
            self.g3d.evento(texto)
        self.vista.mensaje = texto
        self.eventos.append([round(self.robot.ahora() - self.inicio, 1), texto])

    def guardar(self, nombre):
        CARPETA.mkdir(parents=True, exist_ok=True)
        (CARPETA / nombre).write_text(json.dumps({
            "fecha": time.strftime("%Y-%m-%d %H:%M"), "velocidad": ARGS.velocidad, "holgura": ARGS.holgura,
            "campos": ["t", "x", "y", "theta", "v", "w", "ir -75", "-50", "-25", "0", "25", "50", "75"],
            "muestras": self.muestras, "eventos": self.eventos,
            "obstaculos": [list(o) for o in self.plan.obstaculos]}, ensure_ascii=False), encoding="utf-8")

    def dibujar(self, pose, forzar=False):
        # Con el visor 3D, el mapa 2D (matplotlib, puerto 8001) solo cada 5 s: gasta mucha batería (30/11)
        if self.g3d and not forzar:
            ahora = self.robot.ahora()
            if ahora - getattr(self, "ultimo_2d", -1e9) < 5.0:
                self.vista.tecla()
                return None
            self.ultimo_2d = ahora
        capas = dict(camino=self.camino[::3], ruta=self.ruta[::4],
                     puntos=[(x + r * math.cos(a / 8 * math.pi), y + r * math.sin(a / 8 * math.pi))
                             for x, y, r in self.plan.obstaculos for a in range(16)],
                     marcas=[(s, self.museo["puntos_medidos"][s]["x"], self.museo["puntos_medidos"][s]["y"])
                             for s in self.ronda] + (self.camara.marcas_mapa if self.camara else []),
                     robot=(pose.x, pose.y, pose.theta))
        if forzar:
            return self.vista.actualizar(self.robot.ahora(), forzar=True, **capas)
        if self.dibujo is None or self.dibujo.done():
            self.dibujo = asyncio.ensure_future(self.vista.actualizar(self.robot.ahora(), **capas))
        self.vista.tecla()
        return None

    async def leer(self):
        odo, ir = await asyncio.gather(self.robot.leer_pose(), self.robot.leer_ir())
        pose = self.loc.a_mapa(odo)
        dx, dy = correccion_ir(self.paredes, pose, ir)
        if dx or dy:
            pose = Pose(pose.x + dx, pose.y + dy, pose.theta)
            self.loc.fijar(odo, pose)
        return pose, ir

    async def seguir(self, ruta):
        """Recorre la ruta. Devuelve "ok", ("obstaculo", (x, y)) o "levantado"."""
        self.ruta = ruta
        n, i = len(ruta), 0
        rumbo = [math.atan2(ruta[min(k + 1, n - 1)][1] - ruta[k][1], ruta[min(k + 1, n - 1)][0] - ruta[k][0])
                 for k in range(n)]
        quieto = (self.robot.ahora(), ruta[0])
        seguidas = 0
        self.robot.limpiar_eventos()
        while not self.robot.levantado:
            ahora = self.robot.ahora()
            pose, ir = await self.leer()
            retraso = min(0.4, ahora - self.anterior) if self.anterior else 0.0
            self.anterior = ahora
            futuro = Pose(pose.x + self.v_ant * retraso * math.cos(math.radians(pose.theta)),
                          pose.y + self.v_ant * retraso * math.sin(math.radians(pose.theta)),
                          pose.theta + self.w_ant * retraso)
            while i < n - 1 and math.dist(ruta[i + 1], (pose.x, pose.y)) <= math.dist(ruta[i], (pose.x, pose.y)):
                i += 1
            falta = math.dist((pose.x, pose.y), ruta[-1])
            delante = min(ir[3], ir[2], ir[4])
            ocupado = falta < 80.0 and delante < UMBRAL_OBSTACULO_CM + EXTRA_CM / 3
            if falta < 6.0 or ocupado:
                await self.robot.parar()
                self.v_ant = self.w_ant = 0.0
                if ocupado:
                    self.avisar(f"Hay algo donde iba a parar (a {delante:.0f} cm): me quedo aquí.")
                return "ok"
            sx = pose.x + 17 * math.cos(math.radians(pose.theta))
            sy = pose.y + 17 * math.sin(math.radians(pose.theta))
            esperado = min(rayo(self.paredes, sx, sy, pose.theta + d, 80.0) for d in (-35, -20, -10, 0, 10, 20, 35))
            sospecha = delante < UMBRAL_OBSTACULO_CM + EXTRA_CM / 3 and esperado > delante + 25.0 and falta > delante + 20.0
            nuevo = sospecha and seguidas >= 1
            seguidas = seguidas + 1 if sospecha else 0
            atascado = ahora - quieto[0] > 15.0
            if self.robot.choque and esperado < 30.0:
                self.avisar("Roce con una pared del plano: me separo y vuelvo a calcular el camino.")
                await self.robot.parar()
                await self.robot.avanzar(-8)
                self.robot.limpiar_eventos()
                self.v_ant = self.w_ant = 0.0
                return "pared"
            if self.robot.choque or nuevo or atascado:
                d = 0.0 if self.robot.choque or atascado else delante
                r = math.radians(pose.theta)
                obstaculo = (pose.x + (17 + d + 10) * math.cos(r), pose.y + (17 + d + 10) * math.sin(r))
                motivo = "choque" if self.robot.choque else ("no avanzo" if atascado else f"algo a {delante:.0f} cm")
                self.avisar(f"Obstáculo que no está en el plano ({motivo}) hacia ({obstaculo[0]:.0f}, "
                            f"{obstaculo[1]:.0f}): paro y busco otro camino.")
                await self.robot.parar()
                await self.robot.avanzar(-8)
                self.robot.limpiar_eventos()
                self.v_ant = self.w_ant = 0.0
                return "obstaculo", obstaculo
            if math.dist(quieto[1], (pose.x, pose.y)) > 5.0:
                quieto = (ahora, (pose.x, pose.y))
            giro = max(abs(math.degrees(normalizar_angulo_rad(rumbo[min(i + k, n - 1)] - rumbo[i])))
                       for k in range(1, 15))
            v_max = min(ARGS.velocidad if giro < 25.0 else 15.0,
                        max(4.0, math.sqrt(2 * FRENADA_CM_S2 * max(0.0, falta - 3.0))))
            f, c = self.plan.a_celda(pose.x, pose.y)
            libre = self.plan.dist[f, c] - config.RADIO_ROBOT_CM - EXTRA_CM
            if libre < 8.0:
                v_max = min(v_max, VELOCIDAD_PASO_ESTRECHO)
            elif libre < 15.0:
                v_max = min(v_max, VELOCIDAD_CERCA_PARED)
            mirar = max(15.0, v_max)
            j, recorrido = i, 0.0
            while recorrido < mirar and j < n - 1:
                recorrido += math.dist(ruta[j], ruta[j + 1])
                j += 1
            alfa = normalizar_angulo(math.degrees(math.atan2(ruta[j][1] - futuro.y, ruta[j][0] - futuro.x)) -
                                     futuro.theta)
            if abs(alfa) > 50.0:
                v, w = 0.0, math.copysign(110.0, alfa)
            else:
                v, w = v_max, math.degrees(2 * v_max * math.sin(math.radians(alfa)) / mirar)
            cerca_der = min(ir[0], ir[1], ir[2])
            cerca_izq = min(ir[6], ir[5], ir[4])
            escudo = ESCUDO_CM + EXTRA_CM / 2
            if cerca_der < escudo and cerca_izq < escudo:
                w, v = 8.0 * (cerca_izq - cerca_der), min(v, 6.0)
            elif cerca_der < escudo:
                w, v = max(w, 10.0 * (escudo - cerca_der)), min(v, 8.0)
            elif cerca_izq < escudo:
                w, v = min(w, -10.0 * (escudo - cerca_izq)), min(v, 8.0)
            if delante < 6.0:
                v = 0.0
            w = max(-90.0, min(90.0, w))
            self.v_ant, self.w_ant = v, w
            await self.robot.velocidades(v, w)
            if self.g3d:
                self.g3d.robot(pose, self.estado)
            self.camino.append((pose.x, pose.y))
            self.muestras.append([round(ahora - self.inicio, 2), round(pose.x, 1), round(pose.y, 1),
                                  round(pose.theta, 1), round(v, 1), round(w, 1)] + [round(min(x, 999.0), 1) for x in ir])
            self.dibujar(pose)
            if ahora - self.guardado > 20.0:
                self.guardado = ahora
                self.guardar("vigilancia_en_curso.json")
            await self.robot.esperar(0.02)
        return "levantado"

    async def ir_a(self, nombre, x, y):
        self.estado = f"Hacia {nombre}"
        for intento in range(6):
            pose, _ = await self.leer()
            ruta = self.plan.camino((pose.x, pose.y), (x, y))
            if ruta is None:
                self.avisar(f"No hay camino libre hasta {nombre}.")
                return False
            if intento == 0:
                self.avisar(f"Voy a {nombre}: {len(ruta) * 2 / 100:.1f} m.")
            resultado = await self.seguir(ruta)
            if resultado == "ok":
                return True
            if resultado == "levantado":
                return False
            if resultado == "pared":
                continue
            self.plan.anadir_obstaculo(*resultado[1], radio=20.0)
        self.avisar(f"Demasiados obstáculos camino de {nombre}: lo dejo.")
        return False

    async def hueco_para_girar(self):
        """Antes de girar sobre sí mismo: si algo está muy cerca (las esquinas del portátil barren un círculo),
        retrocede un poco."""
        for _ in range(3):
            ir = await self.robot.leer_ir()
            if min(ir) >= 6.0 + EXTRA_CM:
                return
            self.avisar(f"Algo a {min(ir):.0f} cm: retrocedo 10 cm antes de girar.")
            await self.robot.avanzar(-10)

    async def vigilar(self, nombre):
        self.estado = f"Vigilando {nombre}"
        await self.hueco_para_girar()
        if self.camara:
            self.avisar(f"En {nombre}: vigilo con la cámara (8 vistas de 45°).")
            await self.camara.mirar_sala(self.robot, lambda: self.leer_pose_mapa(), nombre)
            if not ARGS.sin_perseguir and self.camara.intruso:
                await self.perseguir(*self.camara.intruso)
            return
        self.avisar(f"En {nombre}: vigilo (giro completo y {ARGS.pausa:.0f} s).")
        for _ in range(2):
            await self.robot.girar(180)
        await self.robot.esperar(ARGS.pausa)

    async def perseguir(self, x, y, sala):
        """Persecución de verdad: sigue al intruso con la cámara a toda velocidad hasta tenerlo a ~80 cm.

        No usa los IR (verían al propio intruso y frenarían). No se choca con las paredes gracias al plano: va recto
        si la línea está libre y, si no, por el camino del plano; cerca de una pared frena. El parachoques sigue
        activo. Termina al alcanzarlo, si lo pierde de vista 4 s o a los 45 s, y sigue la ronda desde donde esté.
        """
        self.estado = "Persiguiendo a un intruso"
        self.avisar(f"⚠ PERSECUCIÓN: intruso en ({x:.0f}, {y:.0f}) en {sala}. Voy a por él a toda velocidad.")
        if self.g3d:
            self.g3d.intruso(x, y)
        objetivo, inicio = (x, y), self.robot.ahora()
        visto, ruta, cuando_ruta, alcanzado = inicio, None, -1e9, False
        buscando = None
        self.robot.limpiar_eventos()
        while self.robot.ahora() - inicio < TIEMPO_PERSECUCION_S and not self.robot.levantado:
            ahora = self.robot.ahora()
            pose = self.loc.a_mapa(await self.robot.leer_pose())
            if self.g3d:
                self.g3d.robot(pose, self.estado)
            observacion = await self.camara.percepcion.observar(quieto=False)
            personas = [o for o in observacion.objetos if o.clase == "persona" and o.distancia]
            if personas:
                persona = min(personas, key=lambda o: o.distancia)
                px, py = punto_visto_en_mapa(pose, persona.distancia, persona.rumbo, config.CAMARA_A_CENTRO_CM)
                if self.camara._dentro(px, py):
                    objetivo, visto, buscando = (px, py), ahora, None
                    if self.g3d:
                        self.g3d.intruso(px, py)
                if persona.distancia < DISTANCIA_ALCANCE_CM:
                    alcanzado = True
                    break
            elif ahora - visto > 4.0 and math.dist((pose.x, pose.y), objetivo) < 40.0:
                if not buscando:
                    buscando = ahora
                elif ahora - buscando > 4.0:
                    self.avisar("He perdido de vista al intruso.")
                    break
            if self.robot.choque:
                await self.robot.parar()
                await self.robot.avanzar(-10)
                self.robot.limpiar_eventos()
                continue
            if math.dist((pose.x, pose.y), objetivo) < 25.0:
                v, w = 0.0, VELOCIDAD_GIRO_PERSECUCION
            else:
                destino = objetivo
                if not self.plan._a_la_vista((pose.x, pose.y), objetivo):
                    if ruta is None or ahora - cuando_ruta > 1.0:
                        ruta, cuando_ruta = self.plan.camino((pose.x, pose.y), objetivo), ahora
                    if ruta:
                        cerca = min(range(len(ruta)), key=lambda k: math.dist(ruta[k], (pose.x, pose.y)))
                        destino = ruta[min(len(ruta) - 1, cerca + 15)]
                alfa = normalizar_angulo(math.degrees(math.atan2(destino[1] - pose.y, destino[0] - pose.x)) - pose.theta)
                if abs(alfa) > 35.0:
                    v, w = 0.0, math.copysign(VELOCIDAD_GIRO_PERSECUCION, alfa)
                else:
                    v, w = VELOCIDAD_PERSECUCION, max(-90.0, min(90.0, 3.0 * alfa))
                    f, c = self.plan.a_celda(pose.x + 20 * math.cos(math.radians(pose.theta)),
                                             pose.y + 20 * math.sin(math.radians(pose.theta)))
                    if self.plan.dist[f, c] < self.plan.radio + 2.0:
                        v = 10.0
            await self.robot.velocidades(v, w)
            await self.robot.esperar(0.02)
        await self.robot.parar()
        pose = self.loc.a_mapa(await self.robot.leer_pose())
        foto = await self.camara._foto(f"INTRUSO · {sala} · {'alcanzado' if alcanzado else 'perseguido'}")
        texto = (f"⚠ Intruso {'alcanzado' if alcanzado else 'perseguido'} en {self.camara.sala_de(*objetivo)}: "
                 f"el robot ha llegado a ({pose.x:.0f}, {pose.y:.0f}).")
        self.camara.alertas.append((texto, foto))
        self.avisar(f"{texto} Foto: {foto}")
        self.avisar("Persecución terminada: sigo la ronda.")
        self.v_ant = self.w_ant = 0.0

    async def leer_pose_mapa(self):
        pose, _ = await self.leer()
        if self.g3d:
            self.g3d.robot(pose, self.estado, forzar=True)
        return pose

    async def ejecutar(self):
        self.inicio = self.guardado = self.robot.ahora()
        if not ARGS.sin_salida:
            print("Salgo de la base: 30 cm marcha atrás y media vuelta.")
            await self.robot.avanzar(-30)
            await self.robot.girar(180)
        self.salida = salida_de(self.museo)
        self.loc.fijar(await self.robot.leer_pose(), self.salida)
        if ARGS.camara:
            from field_tests.vigilancia_camara import VigilanciaCamara
            fijos = [(o["x"], o["y"], o["radio"]) for o in self.museo.get("obstaculos", [])]
            telegram = None
            if ARGS.telegram:
                import os
                from dotenv import load_dotenv
                from avisos.telegram import NotificadorTelegram
                load_dotenv(config.RAIZ / ".env")
                if os.getenv("TELEGRAM_TOKEN") and os.getenv("TELEGRAM_CHAT_ID"):
                    telegram = NotificadorTelegram(os.getenv("TELEGRAM_TOKEN"), os.getenv("TELEGRAM_CHAT_ID"))
                else:
                    print("Sin TELEGRAM_TOKEN o TELEGRAM_CHAT_ID en .env: los avisos solo salen aquí.")
            al_alertar = (lambda tipo, x, y, texto, foto, ancho, alto:
                          self.g3d.alerta(tipo, x, y, texto, foto, ancho, alto, texto)) if self.g3d else None
            self.camara = VigilanciaCamara(self.plan, fijos, self.avisar, memorizar=ARGS.memorizar,
                                           al_alertar=al_alertar,
                                           salas=self.museo.get("salas", []), telegram=telegram,
                                           al_momento=ARGS.telegram_al_momento)
            self.camara.cortar_con_intruso = not ARGS.sin_perseguir
            self.avisar("Cámara: aprendo el color del suelo." + (" Primera ronda: memorizo lo que hay."
                        if self.camara.primera else " Comparo con la primera ronda."))
            await self.camara.preparar()
        vistas = []
        for sala in self.ronda:
            punto = self.museo["puntos_medidos"][sala]
            if await self.ir_a(sala, punto["x"], punto["y"]):
                if punto.get("vigilar", True):
                    await self.vigilar(sala)
                else:
                    self.avisar(f"Paso por {sala}: libre.")
                vistas.append(sala)
            if self.robot.levantado:
                return
        self.avisar(f"Salas vigiladas: {', '.join(vistas) or 'ninguna'}. Vuelvo a la base.")
        bx, by = self.museo.get("base", [-36, 0])
        espera = (bx + DISTANCIA_ESPERA_CM, by)
        if not await self.ir_a("la zona de espera delante de la base", *espera):
            self.avisar("No puedo volver a la base: me quedo aquí.")
            return
        if ARGS.sin_acoplar:
            self.avisar("Estoy delante de la base.")
            return
        for intento in range(1, 4):
            pose, _ = await self.leer()
            await self.robot.girar(normalizar_angulo(math.degrees(math.atan2(by - pose.y, bx - pose.x)) - pose.theta))
            acoplado = await self.robot.acoplar() or await self.robot.acoplado()
            self.avisar(f"Intento {intento} de acoplarme: {'sí' if acoplado else 'no'}.")
            if acoplado:
                self.avisar("Acoplado a la base.")
                return
            await self.robot.avanzar(-30)
        self.avisar("NO me he podido acoplar tras 3 intentos.")


def normalizar_angulo_rad(a):
    return (a + math.pi) % (2 * math.pi) - math.pi


async def prueba(robot):
    museo = json.loads(config.FICHERO_MUSEO.read_text(encoding="utf-8"))
    mision = Mision(robot, museo)
    bateria = await robot.bateria()
    print(f"Batería: {bateria} % · en directo: {mision.vista.url}")
    if mision.g3d:
        mision.g3d.robot(salida_de(museo), bateria=bateria)
        print(f"Visor 3D para el equipo: {mision.g3d.url}")
    try:
        await mision.ejecutar()
    finally:
        await robot.parar()
        mision.guardar(mision.nombre)
        if mision.dibujo is not None:
            await mision.dibujo
        pose = mision.loc.a_mapa(await robot.leer_pose())
        await mision.dibujar(pose, forzar=True)
        print(f"Misión terminada en {robot.ahora() - mision.inicio:.0f} s · {len(mision.plan.obstaculos)} "
              f"obstáculos nuevos · datos en {CARPETA / mision.nombre}")
        if mision.camara:
            await mision.camara.resumen_final([e[1] for e in mision.eventos])
            mision.camara.terminar()
        if mision.g3d:
            mision.g3d.robot(pose, "Ronda terminada", forzar=True)
        mision.vista.cerrar()


if __name__ == "__main__":
    if not ARGS.con_portatil:
        modo_sin_portatil()
    config.DECELERACION_MAX_CM_S2 = 120.0 if ARGS.con_portatil else 200.0  # con el portátil, frenadas más suaves
    config.ACELERACION_MAX_CM_S2 = 45.0 if ARGS.con_portatil else 50.0
    con_robot(prueba)
