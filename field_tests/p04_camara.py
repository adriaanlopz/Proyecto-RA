"""P04 · Cámara (sin robot): lo que ve el vigilante y una mini ronda con la cámara quieta.

Pon el portátil en el suelo, con la pantalla recta y mirando hacia delante, como irá encima del robot:
  1. Al arrancar aprende el color del suelo con la franja de abajo de la imagen: deja libre el suelo de delante.
  2. Recuadra todo lo que sobresale del suelo con su distancia y su tamaño, sin ponerle nombre.
  3. R memoriza lo que hay (como la primera ronda). Desde ese momento, lo que aparezca sale en rojo como NUEVO, se
     avisa en la consola y se guarda la foto; lo que se quite sale como FALTA.
  4. Una persona o algo que se mueve activa el aviso de PERSECUCIÓN, también con foto.

    python -m field_tests.p04_camara                  ventana en directo
    python -m field_tests.p04_camara --altura 25      altura real de la cámara sobre el suelo (cm)
    python -m field_tests.p04_camara --captura 5      sin ventana: 5 fotos anotadas en datos/capturas y un resumen

Teclas: R memoriza · F aprende otra vez el suelo · M enseña el suelo detectado · S guarda · Q sale
"""
import argparse
import math
import time

import cv2
import numpy as np

import config
from avisos.mensajes import describir, lugar_en_camara
from field_tests.comun import preparar_consola
from vision import vision
from vision.detector import DetectorObjetos
from vision.movimiento import DetectorMovimiento
from vision.overlay import AMBAR, NEGRO, ROJO, Lienzo, caja_deteccion, marco_vigilancia
from vision.percepcion import analizar_escena, aprender_suelo, crear_detector_suelo, dibujar_objetos, etiqueta

VERDE = (90, 200, 90)


def en_suelo(objeto):
    """(adelante, izquierda) en cm desde la cámara."""
    r = math.radians(objeto.rumbo)
    return objeto.distancia * math.cos(r), objeto.distancia * math.sin(r)


class MiniRonda:
    """Compara lo que se ve con lo memorizado por su sitio en el suelo, como hace la ronda con el mapa."""

    def __init__(self, radio=25.0, confirmar=6, ausente=15, pausa_persecucion=6.0):
        self.radio, self.confirmar, self.ausente = radio, confirmar, ausente
        self.pausa_persecucion = pausa_persecucion
        self.referencia = None
        self.pendiente = False
        self.candidatos = []
        self.en_pantalla = []
        self.ultima_persecucion = -1e9

    def memorizar(self, objetos):
        self.referencia = [{"punto": en_suelo(o), "objeto": o, "sin_ver": 0, "avisada": False}
                           for o in objetos if o.clase == config.CLASE_OBJETO and o.distancia]
        self.candidatos = []

    def _cerca(self, a, b):
        return math.dist(a, b) <= self.radio

    def comparar(self, objetos, ahora):
        """(nuevos que avisar, obras que avisar que faltan, intruso que avisar, intruso a la vista).

        El intruso se avisa como mucho una vez cada pausa_persecucion segundos; los nuevos y lo que falta, una vez.
        Mientras hay alguien o algo moviéndose delante no se compara: tapa lo que hay detrás y sus piernas parecerían
        objetos nuevos.
        """
        visible = next((o for o in objetos if o.clase in config.CLASES_INTRUSO or o.en_movimiento), None)
        intruso = None
        if visible and ahora - self.ultima_persecucion > self.pausa_persecucion:
            self.ultima_persecucion = ahora
            intruso = visible
        if self.referencia is None:
            return [], [], intruso, visible
        if visible:
            return [], [], intruso, visible
        self.en_pantalla = []
        quietos = [o for o in objetos if o.clase == config.CLASE_OBJETO and o.distancia and not o.en_movimiento]
        avisar = []
        for objeto in quietos:
            punto = en_suelo(objeto)
            if any(self._cerca(punto, r["punto"]) for r in self.referencia):
                continue
            self.en_pantalla.append(objeto)
            candidato = next((c for c in self.candidatos if self._cerca(punto, c["punto"])), None)
            if candidato is None:
                candidato = {"punto": punto, "veces": 0, "avisado": False}
                self.candidatos.append(candidato)
            candidato["veces"] += 1
            candidato["visto"] = True
            if candidato["veces"] >= self.confirmar and not candidato["avisado"]:
                candidato["avisado"] = True
                avisar.append(objeto)
        self.candidatos = [c for c in self.candidatos if c.pop("visto", False) or c["avisado"]]
        faltan = []
        for r in self.referencia:
            visto = any(self._cerca(en_suelo(o), r["punto"]) for o in quietos)
            r["sin_ver"] = 0 if visto else r["sin_ver"] + 1
            if r["sin_ver"] >= self.ausente and not r["avisada"]:
                r["avisada"] = True
                faltan.append(r)
        return avisar, faltan, intruso, visible

    def que_falta(self):
        return [r for r in (self.referencia or []) if r["sin_ver"] >= self.ausente]


def proyectar(punto, fx, fy, cx, cy, altura, inclinacion):
    """Píxel (u, v) del suelo en un punto (adelante, izquierda) cm, o None si no se ve."""
    adelante, izquierda = punto
    if adelante <= 1:
        return None
    angulo = math.degrees(math.atan2(altura, adelante)) - inclinacion
    return int(cx - fx * izquierda / adelante), int(cy + fy * math.tan(math.radians(angulo)))


def pintar(imagen, objetos, suelo, ronda, parametros, ver_suelo, estado):
    fx, fy, cx, cy, altura, inclinacion = parametros
    salida = imagen.copy()
    if ver_suelo and suelo.mascara_suelo is not None:
        verde = np.zeros_like(salida)
        verde[suelo.mascara_suelo] = VERDE
        salida = cv2.addWeighted(salida, 1.0, verde, 0.35, 0)
    lienzo = Lienzo(salida)
    nuevos = ronda.en_pantalla
    normales = [o for o in objetos if not any(o is n for n in nuevos)]
    dibujar_objetos(lienzo, normales)
    for objeto in nuevos:
        caja_deteccion(lienzo, objeto.caja, "NUEVO · " + etiqueta(objeto), ROJO)
    for r in ronda.que_falta():
        pixel = proyectar(r["punto"], fx, fy, cx, cy, altura, inclinacion)
        if pixel:
            cv2.circle(salida, pixel, 26, ROJO, 3, cv2.LINE_AA)
            lienzo.texto("FALTA", pixel[0] - 22, pixel[1] - 50, 14, (255, 255, 255), fondo=ROJO, negrita=True)
    marco_vigilancia(lienzo, "P04 · Mini ronda")
    lienzo.texto(estado, 10, 38, 14, NEGRO, fondo=AMBAR if "PERSECUCIÓN" not in estado else ROJO, negrita=True)
    return lienzo.terminar()


def guardar(imagen, tipo):
    carpeta = config.DATOS / "capturas"
    carpeta.mkdir(parents=True, exist_ok=True)
    ruta = carpeta / f"{tipo}_{time.strftime('%H%M%S')}.jpg"
    vision.guardar_imagen(ruta, imagen)
    return ruta


def main():
    preparar_consola()
    p = argparse.ArgumentParser()
    p.add_argument("--camara", default=str(config.CAMARA_FUENTE))
    p.add_argument("--altura", type=float, default=config.CAMARA_ALTURA_CM, help="altura de la cámara sobre el suelo (cm)")
    p.add_argument("--inclinacion", type=float, default=config.CAMARA_INCLINACION_GRADOS, help="grados hacia abajo")
    p.add_argument("--captura", type=int, default=0, help="número de fotos sin ventana (0 = ventana en directo)")
    p.add_argument("--intervalo", type=float, default=1.5, help="segundos entre fotos en modo captura")
    p.add_argument("--mascara", action="store_true", help="empieza enseñando el suelo detectado en verde")
    args = p.parse_args()
    cfg = vision.cargar_config()
    calibracion = vision.cargar_calibracion(vision.CARPETA / cfg["calibracion"])
    if calibracion is None:
        print("Sin calibración: se usa una aproximada (distancias orientativas).")
    detector = DetectorObjetos(confianza=config.CONFIANZA_MINIMA)
    suelo = crear_detector_suelo()
    movimiento = DetectorMovimiento(area_minima=config.AREA_MIN_MOVIMIENTO_PX)
    ronda = MiniRonda()
    ver_suelo = args.mascara
    avisado_suelo = False
    print("Deja libre el suelo de delante: aprendiendo su color... R memoriza · F suelo · M máscara · S guarda · Q sale")
    with vision.CamaraMovil(args.camara) as camara:
        numero, fotos = 0, 0
        while True:
            imagen, numero = camara.esperar_imagen(5.0, numero)
            if imagen is None:
                print("No llega imagen de la cámara.")
                break
            alto, ancho = imagen.shape[:2]
            matriz, _ = (calibracion or vision.calibracion_aproximada(ancho, alto)).para(ancho, alto)
            parametros = (matriz[0, 0], matriz[1, 1], matriz[0, 2], matriz[1, 2], args.altura, args.inclinacion)
            detecciones = detector.detectar(imagen)
            if suelo.modelo.fotos < config.FOTOS_APRENDER_SUELO:
                if aprender_suelo(suelo, imagen, detecciones):
                    if suelo.modelo.fotos == config.FOTOS_APRENDER_SUELO:
                        print("Suelo aprendido. Pulsa R cuando esté todo colocado (primera ronda).")
                elif not avisado_suelo:
                    avisado_suelo = True
                    print("Hay alguien justo delante: espero a que se aparte para aprender el suelo.")
            objetos = analizar_escena(imagen, *parametros[:4], detector, suelo, movimiento, args.altura, args.inclinacion,
                                      detecciones=detecciones)
            avisar, faltan, intruso, visible = ronda.comparar(objetos, time.monotonic())
            if ronda.pendiente and not visible:
                ronda.pendiente = False
                ronda.memorizar(objetos)
                print(f"Memorizados {len(ronda.referencia)} objetos: lo que aparezca a partir de ahora es NUEVO.")
            if visible:
                estado = f"PERSECUCIÓN · {describir(visible.clase, en_movimiento=visible.clase == config.CLASE_OBJETO)}"
            elif ronda.referencia is None:
                estado = "Aprendiendo el suelo..." if suelo.modelo.fotos < config.FOTOS_APRENDER_SUELO else \
                    f"{len([o for o in objetos if o.clase == config.CLASE_OBJETO])} objetos · R para memorizar"
            else:
                estado = (f"Ronda: {len(ronda.referencia)} memorizados · {len(ronda.en_pantalla)} nuevos · "
                          f"{len(ronda.que_falta())} faltan")
            salida = pintar(imagen, objetos, suelo, ronda, parametros, ver_suelo, estado)
            for objeto in avisar:
                ruta = guardar(salida, "nuevo")
                print(f"🚨 NUEVO: {describir(objeto.clase, objeto.ancho_cm, objeto.alto_cm)} "
                      f"{lugar_en_camara(objeto.distancia, objeto.rumbo)} · foto {ruta.name}")
            for r in faltan:
                o = r["objeto"]
                ruta = guardar(salida, "falta")
                print(f"🖼️ FALTA: {describir(o.clase, o.ancho_cm, o.alto_cm)} que estaba "
                      f"{lugar_en_camara(o.distancia, o.rumbo)} · foto {ruta.name}")
            if intruso:
                ruta = guardar(salida, "persecucion")
                donde = f" {lugar_en_camara(intruso.distancia, intruso.rumbo)}" if intruso.distancia else ""
                que = describir(intruso.clase, en_movimiento=intruso.clase == config.CLASE_OBJETO)
                print(f"🚷 PERSECUCIÓN: {que}{donde} · foto {ruta.name}")
            if args.captura:
                if suelo.modelo.fotos < config.FOTOS_APRENDER_SUELO:
                    continue
                fotos += 1
                ruta = guardar(salida, f"captura_{fotos}")
                textos = [etiqueta(o) for o in objetos]
                print(f"Foto {fotos}: {', '.join(textos) if textos else 'nada detectado'} · {ruta.name}")
                if fotos >= args.captura:
                    break
                time.sleep(args.intervalo)
                continue
            cv2.imshow("P04 mini ronda (R memoriza, F suelo, M mascara, S guarda, Q sale)", vision.para_mostrar(salida))
            tecla = cv2.waitKey(1) & 0xFF
            if tecla == ord("q"):
                break
            if tecla == ord("r"):
                ronda.pendiente = True
                print("Memorizo en cuanto no haya nadie moviéndose delante...")
            elif tecla == ord("f"):
                suelo.modelo.olvidar()
                avisado_suelo = False
                print("Aprendiendo otra vez el suelo: deja libre la parte de abajo de la imagen.")
            elif tecla == ord("m"):
                ver_suelo = not ver_suelo
            elif tecla == ord("s"):
                print(f"Guardada {guardar(salida, 'captura')}")
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
