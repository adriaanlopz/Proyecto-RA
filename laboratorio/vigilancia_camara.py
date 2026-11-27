"""Vigilancia con la cámara para P17: en cada sala gira en 8 pasos de 45°, mira con la cámara y compara con la
primera ronda.

  - Objetos sin nombre (lo que sobresale del suelo) a menos de 2,5 m: se sitúan en el plano con la pose del robot.
    Se descartan las paredes y los obstáculos fijos del plano (la columna). Cada objeto se apunta con la sala en la
    que cae por sus coordenadas (lo que no está en Da Vinci ni en dinosaurios es la sala principal).
  - Primera ronda (no hay referencia o --memorizar): se guardan los objetos de cada sala en
    datos/vigilancia/referencia.json.
  - Rondas siguientes: lo que esté a más de 35 cm de todo lo memorizado es NUEVO; lo memorizado que no aparece, FALTA.
    Cada aviso lleva su foto en datos/capturas.
  - Una persona o algo que se mueve: aviso de PERSECUCIÓN con foto (la persecución en sí, más adelante).
"""
import json
import math
import time
from pathlib import Path

import config
from nucleo.geometria import punto_visto_en_mapa
from vision.percepcion import PercepcionCamara

CARPETA = config.DATOS / "vigilancia"
REFERENCIA = CARPETA / "referencia.json"
PASOS = 8
DISTANCIA_MAXIMA_CM = 200.0
MISMO_OBJETO_CM = 35.0
ESPERA_TRAS_GIRO_S = 1.2  # el portátil tiembla en el soporte después de girar
MAX_ZONAS_MOVIMIENTO = 3  # más zonas a la vez = la cámara se ha movido, no es un intruso


class VigilanciaCamara:
    def __init__(self, plan, fijos, avisar=print, memorizar=False, salas=(), telegram=None):
        self.telegram = telegram
        self.alertas = []  # (texto, ruta de la foto) para Telegram
        self.salas = {s["nombre"]: s for s in salas}
        self.percepcion = PercepcionCamara()
        self.plan = plan
        self.fijos = fijos
        self.avisar = avisar
        existe = REFERENCIA.exists() and not memorizar
        self.referencia = json.loads(REFERENCIA.read_text(encoding="utf-8")) if existe else {}
        self.primera = not existe
        self.resumen = []
        self.marcas_mapa = []  # (texto, x, y) para el mapa en directo

    async def preparar(self):
        """Aprende el color del suelo con las primeras imágenes. Se repite en cada sala, porque la luz cambia de
        una zona a otra del circuito y un solo modelo de suelo no vale para todo (27/11)."""
        for _ in range(config.FOTOS_APRENDER_SUELO + 1):
            await self.percepcion.observar(quieto=False)

    def _en_sala(self, sala, x, y):
        """Dentro del rectángulo de la sala (si la sala está en el plano); los pasos sin sala valen todos."""
        r = self.salas.get(sala)
        return r is None or (r["x0"] + 5 <= x <= r["x1"] - 5 and r["y0"] + 5 <= y <= r["y1"] - 5)

    def _dentro(self, x, y):
        """Dentro del circuito según el plano (lo de fuera, visto por huecos o por encima, no cuenta)."""
        f, c = self.plan.a_celda(x, y)
        return self.plan.dist[f, c] > 0

    def _valido(self, x, y):
        f, c = self.plan.a_celda(x, y)
        if self.plan.dist[f, c] < 3.0:
            return False
        return all(math.dist((x, y), (ox, oy)) > r + 25.0 for ox, oy, r in self.fijos)

    def sala_de(self, x, y):
        """Sala en la que cae un punto del plano (Da Vinci y dinosaurios primero; si no, la principal)."""
        for nombre in sorted(self.salas, key=lambda n: n == "Sala principal"):
            r = self.salas[nombre]
            if r["x0"] <= x <= r["x1"] and r["y0"] <= y <= r["y1"]:
                return nombre
        return "Sala principal"

    async def _guardar_vista(self, sala, paso):
        """Cada una de las 8 vistas, aunque no haya nada, para revisar qué ha visto."""
        datos = await self.percepcion.foto(f"{sala} · vista {paso + 1} de {PASOS}")
        if datos:
            carpeta = config.DATOS / "capturas" / f"vistas_{time.strftime('%Y%m%d_%H%M')}"
            carpeta.mkdir(parents=True, exist_ok=True)
            (carpeta / f"{sala.replace(' ', '_')}_{paso + 1}.jpg").write_bytes(datos)

    async def _foto(self, titulo):
        datos = await self.percepcion.foto(titulo)
        if not datos:
            return None
        self.numero_foto = getattr(self, "numero_foto", 0) + 1
        ruta = config.DATOS / "capturas" / f"vigilancia_{time.strftime('%Y%m%d_%H%M%S')}_{self.numero_foto}.jpg"
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_bytes(datos)
        return ruta

    async def _mirar(self, robot):
        """Imagen con el robot quieto: dos fotos seguidas para que el detector de movimiento compare la misma vista."""
        await robot.esperar(ESPERA_TRAS_GIRO_S)
        for _ in range(2):
            self.percepcion.movimiento.reiniciar()
            await self.percepcion.observar(quieto=True)
            await robot.esperar(0.3)
            observacion = await self.percepcion.observar(quieto=True)
            if sum(1 for o in observacion.objetos if o.en_movimiento) <= MAX_ZONAS_MOVIMIENTO:
                return observacion
            await robot.esperar(0.8)
        for o in observacion.objetos:
            o.en_movimiento = False
        observacion.objetos = [o for o in observacion.objetos if o.clase != "movimiento"]
        return observacion

    async def mirar_sala(self, robot, leer_pose, sala):
        encontrados, intrusos = [], 0
        self.percepcion.aprender_suelo_de_nuevo()
        await self.preparar()
        for paso in range(PASOS):
            if paso:
                await robot.girar(360.0 / PASOS)
            pose = await leer_pose()
            observacion = await self._mirar(robot)
            await self._guardar_vista(sala, paso)
            for o in observacion.objetos:
                if o.clase == "persona" or o.en_movimiento:
                    if not o.distancia or not self._dentro(*punto_visto_en_mapa(pose, o.distancia, o.rumbo,
                                                                                    config.CAMARA_A_CENTRO_CM)):
                        continue
                    intrusos += 1
                    if intrusos <= 2:
                        que = "Intruso" if o.clase == "persona" else "Algo que se mueve"
                        ruta = await self._foto(f"{que.upper()} · {sala}")
                        distancia = f"a {o.distancia:.0f} cm" if o.distancia else ""
                        self.avisar(f"⚠ {que} en {sala} {distancia}: activaría la persecución. Foto: {ruta}")
                        self.alertas.append((f"⚠ {que} en {sala} {distancia}", ruta))
                    continue
                if o.clase != config.CLASE_OBJETO or not o.distancia or o.distancia > DISTANCIA_MAXIMA_CM:
                    continue
                x, y = punto_visto_en_mapa(pose, o.distancia, o.rumbo, config.CAMARA_A_CENTRO_CM)
                if self._valido(x, y):
                    encontrados.append({"x": round(x), "y": round(y), "sala": self.sala_de(x, y),
                                        "ancho": round(o.ancho_cm or 0),
                                        "alto": round(o.alto_cm or 0), "paso": paso})
                    if self.primera or self._es_nuevo(sala, x, y):
                        encontrados[-1]["foto"] = str(await self._foto(f"{sala} · objeto en ({x:.0f}, {y:.0f})"))
        unicos = []
        for e in encontrados:
            if all(math.dist((e["x"], e["y"]), (u["x"], u["y"])) > MISMO_OBJETO_CM for u in unicos):
                unicos.append(e)
        if self.primera:
            self.referencia[sala] = unicos
            self.marcas_mapa += [(f"obra ({u['ancho']}×{u['alto']} cm)", u["x"], u["y"]) for u in unicos]
            donde = ", ".join(f"{u['sala']} ({u['x']}, {u['y']})" for u in unicos)
            self.avisar(f"Primera ronda desde {sala}: memorizo {len(unicos)} obra"
                        f"{'' if len(unicos) == 1 else 's'}{': ' + donde if unicos else ''}.")
        else:
            self._comparar(sala, unicos)
        self.resumen.append((sala, len(unicos), intrusos))
        await self._enviar_alertas()

    async def _enviar_alertas(self):
        """Manda por Telegram los avisos de la sala (con foto si la hay). Si falla la red, sigue la ronda."""
        alertas, self.alertas = self.alertas, []
        if not self.telegram:
            return
        for texto, ruta in alertas:
            try:
                if ruta and Path(str(ruta)).exists():
                    await self.telegram.enviar_imagen(Path(str(ruta)).read_bytes(), "🤖 Robot vigilante\n" + texto)
                else:
                    await self.telegram.enviar_texto("🤖 Robot vigilante\n" + texto)
            except Exception as error:  # noqa: BLE001
                print(f"[Telegram] No se ha podido enviar el aviso: {error!r}")

    def _es_nuevo(self, sala, x, y):
        return all(math.dist((x, y), (r["x"], r["y"])) > MISMO_OBJETO_CM for r in self._referencia(sala))

    def _referencia(self, sala):
        return [r for r in self.referencia.get(sala, []) if self._valido(r["x"], r["y"])]

    def _comparar(self, sala, vistos):
        nuevos = [v for v in vistos if self._es_nuevo(sala, v["x"], v["y"])]
        faltan = [r for r in self._referencia(sala)
                  if all(math.dist((r["x"], r["y"]), (v["x"], v["y"])) > MISMO_OBJETO_CM for v in vistos)]
        self.marcas_mapa += [("¿EXPLOSIVO?", n["x"], n["y"]) for n in nuevos]
        self.marcas_mapa += [("¿ROBO?", f["x"], f["y"]) for f in faltan]
        for n in nuevos:
            self.alertas.append((f"🔴 POSIBLE EXPLOSIVO en {n.get('sala', sala)}: objeto que no estaba, en "
                                 f"({n['x']}, {n['y']}) cm, unos {n['ancho']} × {n['alto']} cm.", n.get("foto")))
            self.avisar(f"🔴 POSIBLE EXPLOSIVO en {n.get('sala', sala)} (visto desde {sala}): objeto que no estaba, "
                        f"en ({n['x']}, {n['y']}), unos {n['ancho']} × {n['alto']} cm. "
                        f"Foto: {n.get('foto')}")
        for f in faltan:
            self.alertas.append((f"🟠 POSIBLE ROBO en {f.get('sala', sala)}: falta la obra de ({f['x']}, {f['y']}).", None))
            self.avisar(f"🟠 POSIBLE ROBO en {f.get('sala', sala)} (visto desde {sala}): falta la obra que había en "
                        f"({f['x']}, {f['y']}).")
        if not nuevos and not faltan:
            self.avisar(f"{sala}: todo en orden, nada sospechoso.")

    async def resumen_final(self, eventos):
        """Mensaje al grupo al acabar la ronda, haya o no avisos, para saber que la ronda se ha hecho."""
        if not self.telegram:
            return
        avisos = [e for e in eventos if e.startswith(("🔴", "🟠", "⚠"))]
        salas = ", ".join(f"{sala} ({n} objeto{'' if n == 1 else 's'})" for sala, n, _ in self.resumen) or "ninguna"
        final = next((e for e in reversed(eventos) if "coplad" in e or "base" in e), "")
        lineas = ["🤖 Robot vigilante · ronda terminada", f"Salas vigiladas: {salas}",
                  f"{len(avisos)} aviso{'' if len(avisos) == 1 else 's'}"
                  + (": " + " | ".join(avisos) if avisos else " · todo en orden, nada sospechoso")]
        if final:
            lineas.append(final)
        texto = "\n".join(lineas)
        try:
            await self.telegram.enviar_texto(texto)
        except Exception as error:  # noqa: BLE001
            print(f"[Telegram] No se ha podido enviar el resumen: {error!r}")

    def terminar(self):
        if self.primera and self.referencia:
            CARPETA.mkdir(parents=True, exist_ok=True)
            REFERENCIA.write_text(json.dumps(self.referencia, ensure_ascii=False, indent=2), encoding="utf-8")
            self.avisar(f"Referencia de la primera ronda guardada en {REFERENCIA}.")
        self.percepcion.cerrar()
