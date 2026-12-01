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

import cv2
import numpy as np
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
ALTO_MAXIMO_FIABLE_CM = 80.0  # pegado a una pared, la mide con ella (30/11: 288 cm): entonces no se da
DISTANCIA_CERCANO_CM = 50.0  # objetos que asoman por abajo: más cerca de lo que la cámara ve el suelo
LUZ_MAXIMA_CERCANO = 55  # solo oscuros (L de Lab sobre 255): el suelo y los cartones son claros
ESPERA_TRAS_GIRO_S = 1.2  # el portátil tiembla en el soporte después de girar
MAX_ZONAS_MOVIMIENTO = 3  # más zonas a la vez = la cámara se ha movido, no es un intruso


def tamano(objeto):
    """«unos 14 × 18 cm», o solo el ancho si el alto no es fiable."""
    if objeto.get("alto"):
        return f"unos {objeto['ancho']} × {objeto['alto']} cm"
    return f"unos {objeto['ancho']} cm de ancho"


class VigilanciaCamara:
    def __init__(self, plan, fijos, avisar=print, memorizar=False, salas=(), telegram=None, al_momento=False,
                 al_alertar=None):
        self.al_alertar = al_alertar  # (tipo, x, y, texto, foto, ancho, alto) para el visor 3D
        self.al_momento = al_momento  # False: los avisos se mandan al final, con el robot ya acoplado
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
        self.intruso = None  # (x, y, sala) del primer intruso dentro del circuito en la última sala
        self.cortar_con_intruso = True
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

    def _cercanos(self, pose):
        """Objetos oscuros pegados al robot: asoman por el borde de abajo de la imagen y no se ve dónde tocan el suelo
        (la cámara ve el suelo desde unos 57 cm). Se sitúan a 50 cm en su dirección. Devuelve [(x, y, ancho cm)].

        30/11: en la sala de los dinosaurios (82 cm de fondo) casi todo queda a menos de 57 cm del centro.
        """
        imagen = self.percepcion.ultima
        modelo = self.percepcion.suelo.modelo
        if imagen is None or not modelo.listo:
            return []
        matriz, _ = self.percepcion._parametros(imagen)
        fx, cx = matriz[0, 0], matriz[0, 2]
        alto, ancho = imagen.shape[:2]
        franja = slice(alto - 28, alto - 4)
        suelo = modelo.suelo(imagen)
        no_suelo = (~suelo[franja, :]).mean(axis=0) > 0.7
        luz = cv2.cvtColor(imagen, cv2.COLOR_BGR2LAB)[..., 0]
        claro_suelo = float(np.median(luz[alto // 2:][suelo[alto // 2:]])) if suelo[alto // 2:].any() else 150.0
        # Casi negro y mucho más oscuro que el suelo de esta imagen: la sombra del robot no cuenta (30/11)
        umbral = min(LUZ_MAXIMA_CERCANO, 0.45 * claro_suelo)
        oscuro = luz[franja, :].mean(axis=0) < umbral
        columnas = no_suelo & oscuro
        encontrados, inicio = [], None
        for c in range(ancho + 1):
            dentro = c < ancho and columnas[c]
            if dentro and inicio is None:
                inicio = c
            elif not dentro and inicio is not None:
                if 25 <= c - inicio <= 0.6 * ancho:
                    u = (inicio + c - 1) / 2
                    rumbo = -math.degrees(math.atan2(u - cx, fx))
                    x, y = punto_visto_en_mapa(pose, DISTANCIA_CERCANO_CM, rumbo, config.CAMARA_A_CENTRO_CM)
                    encontrados.append((x, y, (c - inicio) * DISTANCIA_CERCANO_CM / fx))
                inicio = None
        return encontrados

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
        for intento in range(2):
            self.percepcion.movimiento.reiniciar()
            await self.percepcion.observar(quieto=True)
            if intento == 0:
                self.percepcion.aprender_suelo_aqui()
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
        self.intruso = None
        self.percepcion.aprender_suelo_de_nuevo()
        await self.preparar()
        for paso in range(PASOS):
            if self.intruso and self.cortar_con_intruso:
                break  # hay un intruso: se corta la vigilancia de la sala para perseguirlo ya
            if paso:
                await robot.girar(360.0 / PASOS)
            pose = await leer_pose()
            observacion = await self._mirar(robot)
            await self._guardar_vista(sala, paso)
            for x, y, ancho in self._cercanos(pose):
                if self._valido(x, y):
                    encontrados.append({"x": round(x), "y": round(y), "sala": self.sala_de(x, y),
                                        "ancho": round(ancho), "alto": 0, "paso": paso, "cerca": True})
                    if self.primera or self._es_nuevo(sala, x, y):
                        encontrados[-1]["foto"] = str(await self._foto(f"{sala} · objeto cerca en ({x:.0f}, {y:.0f})"))
            for o in observacion.objetos:
                if o.clase == "persona" or o.en_movimiento:
                    if not o.distancia:
                        continue
                    ix, iy = punto_visto_en_mapa(pose, o.distancia, o.rumbo, config.CAMARA_A_CENTRO_CM)
                    if not self._dentro(ix, iy):
                        continue
                    intrusos += 1
                    if self.intruso is None and o.distancia <= 350.0:
                        self.intruso = (ix, iy, sala)
                    if intrusos <= 2:
                        que = "INTRUSO (persona dentro del museo)" if o.clase == "persona" else "Algo que se mueve"
                        ruta = await self._foto(f"{que.upper()} · {sala}")
                        distancia = f"a {o.distancia:.0f} cm" if o.distancia else ""
                        self.avisar(f"⚠ {que} en la {sala} {distancia}: voy a por él. Foto: {ruta}")
                        self.alertas.append((f"⚠ {que} en {sala} {distancia}", ruta))
                        if self.al_alertar:
                            self.al_alertar("intruso", ix, iy, f"{que} en {sala}", ruta, None, None)
                    continue
                if o.clase != config.CLASE_OBJETO or not o.distancia or o.distancia > DISTANCIA_MAXIMA_CM:
                    continue
                x, y = punto_visto_en_mapa(pose, o.distancia, o.rumbo, config.CAMARA_A_CENTRO_CM)
                if self._valido(x, y):
                    alto = o.alto_cm or 0
                    encontrados.append({"x": round(x), "y": round(y), "sala": self.sala_de(x, y),
                                        "ancho": round(o.ancho_cm or 0),
                                        "alto": round(alto) if alto <= ALTO_MAXIMO_FIABLE_CM else 0, "paso": paso})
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
        if self.al_momento:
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
        self.marcas_mapa += [("ROBADA", f["x"], f["y"]) for f in faltan]
        for n in nuevos:
            donde = n.get("sala", sala)
            texto = "\n".join([
                f"🔴 POSIBLE EXPLOSIVO en la {donde}",
                f"Hay un objeto que en la primera ronda NO estaba: en ({n['x']}, {n['y']}) cm, {tamano(n)}.",
                "Puede ser un paquete sospechoso: que nadie se acerque y avisad a seguridad."])
            if self.al_alertar:
                self.al_alertar("nuevo", n["x"], n["y"], f"Posible explosivo en la {donde}: objeto que no estaba, "
                                f"{tamano(n)}", n.get("foto"), n["ancho"], n["alto"])
            self.alertas.append((texto, n.get("foto")))
            self.avisar(texto.replace("\n", " ") + f" (visto desde {sala}). Foto: {n.get('foto')}")
        for f in faltan:
            donde = f.get("sala", sala)
            texto = "\n".join([
                f"🟠 OBRA ROBADA en la {donde}",
                f"En la primera ronda había una obra en ({f['x']}, {f['y']}) cm ({tamano(f)}) y ahora NO está.",
                "Revisad las cámaras y las salidas del museo."])
            if self.al_alertar:
                self.al_alertar("desaparecido", f["x"], f["y"], f"Obra robada en la {donde}: estaba en la primera "
                                f"ronda y ya no está", f.get("foto"), None, None)
            self.alertas.append((texto, f.get("foto")))
            self.avisar(texto.replace("\n", " ") + f" (visto desde {sala}).")
        if not nuevos and not faltan:
            self.avisar(f"{sala}: todo en orden: las obras siguen en su sitio y no hay nada sospechoso.")

    async def resumen_final(self, eventos):
        """Al acabar la ronda: los avisos que queden (con foto) y un resumen, haya o no avisos.

        Se manda cuando el robot ya no usa el Bluetooth: la wifi y el Bluetooth del portátil comparten antena y el
        27/11 se cortó el Bluetooth justo después de mandar una foto a mitad de ronda."""
        if not self.telegram:
            return
        await self._enviar_alertas()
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
