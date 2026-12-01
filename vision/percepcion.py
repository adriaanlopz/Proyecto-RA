"""Percepción real con la webcam del portátil: marcas ArUco, objetos sin nombre, personas y movimiento.

  - Objeto: todo lo que sobresale del suelo (vision.suelo), con su distancia y su tamaño. No se le pone nombre.
  - Persona: la única clase de YOLO que se usa, porque la reconoce bien. Las demás cajas de YOLO solo sirven para
    saber hasta dónde llega por arriba un objeto que se confunde con el fondo.
  - Movimiento: diferencia entre imágenes seguidas con el robot quieto. Un objeto que se mueve es un intruso
    (por ejemplo, otro robot).

Devuelve las mismas observaciones (nucleo.tipos.Observacion) que la cámara simulada, así que el resto del
programa no sabe si está en el robot o en el simulador.
"""
import asyncio

import cv2

import config
from avisos.mensajes import describir, metros
from nucleo.tipos import MarcaVista, ObjetoVisto, Observacion
from vision import vision
from vision.detector import DetectorObjetos
from vision.geometria_camara import medir_objeto
from vision.movimiento import DetectorMovimiento
from vision.overlay import AMBAR, ROJO, Lienzo, caja_deteccion, marco_vigilancia
from vision.suelo import DetectorSuelo, alto_en_fila


def _solapan(a, b):
    return not (a[2] < b[0] or b[2] < a[0] or a[3] < b[1] or b[3] < a[1])


def _misma_cosa(caja_yolo, caja_suelo):
    """True si la caja de YOLO es el mismo objeto visto entero: comparten columnas y apoyan en la misma fila."""
    comun = min(caja_yolo[2], caja_suelo[2]) - max(caja_yolo[0], caja_suelo[0])
    menor = min(caja_yolo[2] - caja_yolo[0], caja_suelo[2] - caja_suelo[0])
    alto = caja_yolo[3] - caja_yolo[1]
    return menor > 0 and comun >= 0.5 * menor and abs(caja_yolo[3] - caja_suelo[3]) <= max(10, 0.15 * alto)


def _pies_de(caja_suelo, caja_persona):
    """True si lo que sobresale del suelo son los pies de la persona: está bajo su recuadro y apoya donde ella.

    Un objeto delante de la persona apoya más abajo en la imagen (más cerca), así que no se descarta.
    """
    comun = min(caja_suelo[2], caja_persona[2]) - max(caja_suelo[0], caja_persona[0])
    ancho = caja_suelo[2] - caja_suelo[0]
    margen = max(15, 0.1 * (caja_persona[3] - caja_persona[1]))
    return ancho > 0 and comun >= 0.5 * ancho and abs(caja_suelo[3] - caja_persona[3]) <= margen


def crear_detector_suelo():
    return DetectorSuelo(ancho_min_cm=config.ANCHO_MIN_OBJETO_CM, ancho_max_cm=config.ANCHO_MAX_OBJETO_CM,
                         alcance_cm=config.ALCANCE_OBJETOS_CM, alto_min_cm=config.ALTO_MIN_OBJETO_CM)


def aprender_suelo(suelo, imagen, detecciones):
    """Aprende el color del suelo con esta imagen si nadie tapa la franja de abajo. Devuelve True si ha aprendido.

    Si hay una persona en esa franja, sus piernas pasarían por suelo y después no se vería nada de ese color.
    """
    alto, ancho = imagen.shape[:2]
    modelo = suelo.modelo
    franja = (ancho * modelo.margen_lateral, alto * (1 - modelo.franja), ancho * (1 - modelo.margen_lateral), alto)
    if any(clase == "persona" and _solapan(caja, franja) for clase, _, caja in detecciones):
        return False
    modelo.aprender(imagen)
    return True


def analizar_escena(imagen, fx, fy, cx, cy, detector, suelo, movimiento=None, altura_cm=None, inclinacion=None,
                    detecciones=None):
    """Objetos (ObjetoVisto) de una imagen: personas, objetos sin nombre con su tamaño y movimientos."""
    altura_cm = config.CAMARA_ALTURA_CM if altura_cm is None else altura_cm
    inclinacion = config.CAMARA_INCLINACION_GRADOS if inclinacion is None else inclinacion
    if detecciones is None:
        detecciones = detector.detectar(imagen) if detector else []
    personas = [(confianza, caja) for clase, confianza, caja in detecciones if clase == "persona"]
    otras = [caja for clase, _, caja in detecciones if clase != "persona"]
    cambios = movimiento.detectar(imagen) if movimiento else []
    objetos = []
    for confianza, caja in personas:
        rumbo, dist = medir_objeto(caja, "persona", cx, cy, fx, fy, altura_cm, inclinacion)
        se_mueve = any(_solapan(caja, c) for c in cambios)
        objetos.append(ObjetoVisto("persona", rumbo, dist, confianza, caja, se_mueve))
    for bulto in suelo.detectar(imagen, fx, fy, cx, cy, altura_cm, inclinacion):
        if any(_pies_de(bulto.caja, caja) for _, caja in personas):
            continue
        caja, ancho, alto = bulto.caja, bulto.ancho_cm, bulto.alto_cm
        for otra in otras:
            if _misma_cosa(otra, caja):
                caja = (min(caja[0], otra[0]), min(caja[1], otra[1]), max(caja[2], otra[2]), caja[3])
                ancho = max(ancho, (caja[2] - caja[0]) * bulto.adelante / fx)
                alto = max(1.0, alto_en_fila(caja[1], bulto.adelante, cy, fy, altura_cm, inclinacion))
        se_mueve = any(_solapan(caja, c) for c in cambios)
        objetos.append(ObjetoVisto(config.CLASE_OBJETO, bulto.rumbo, bulto.distancia, 1.0, caja, se_mueve,
                                   ancho, alto))
    for caja in cambios:
        if not any(_solapan(caja, o.caja) for o in objetos):
            rumbo, dist = medir_objeto(caja, "movimiento", cx, cy, fx, fy, altura_cm, inclinacion)
            objetos.append(ObjetoVisto("movimiento", rumbo, dist, 0.5, caja, True))
    return objetos


def etiqueta(objeto):
    """Texto del recuadro: «persona 0,87 · 2,1 m», «objeto · 25 × 18 cm · 1,4 m», «movimiento»."""
    if objeto.clase == "persona":
        texto = f"persona {objeto.confianza:.2f}".replace(".", ",")
    elif objeto.clase == config.CLASE_OBJETO:
        texto = describir(objeto.clase, objeto.ancho_cm, objeto.alto_cm, objeto.en_movimiento).replace(" de unos ", " · ")
    else:
        texto = describir(objeto.clase)
    return texto + (f" · {metros(objeto.distancia)} m" if objeto.distancia else "")


def dibujar_objetos(lienzo, objetos, resaltar=None):
    """Recuadros de lo detectado. En rojo, lo que se mueve, las personas y lo que se pide resaltar.

    resaltar: una clase, o «objeto» para el objeto más centrado (el que el robot está mirando al avisar).
    """
    ancho = lienzo.imagen.shape[1]
    centrado = None
    if resaltar == config.CLASE_OBJETO:
        candidatos = [o for o in objetos if o.clase == config.CLASE_OBJETO and o.caja]
        if candidatos:
            centrado = min(candidatos, key=lambda o: abs((o.caja[0] + o.caja[2]) / 2 - ancho / 2))
    for objeto in objetos:
        if not objeto.caja:
            continue
        rojo = objeto is centrado or objeto.en_movimiento or objeto.clase in ("persona", "movimiento") or \
            (resaltar not in (None, config.CLASE_OBJETO) and objeto.clase == resaltar)
        caja_deteccion(lienzo, objeto.caja, etiqueta(objeto), ROJO if rojo else AMBAR)


class PercepcionCamara:
    def __init__(self, fuente=None, detector=None):
        cfg = vision.cargar_config()
        self.camara = vision.CamaraMovil(config.CAMARA_FUENTE if fuente is None else fuente).iniciar()
        self.calibracion = vision.cargar_calibracion(vision.CARPETA / cfg["calibracion"])
        self.detector = detector or DetectorObjetos(confianza=config.CONFIANZA_MINIMA)
        self.suelo = crear_detector_suelo()
        self.movimiento = DetectorMovimiento(area_minima=config.AREA_MIN_MOVIMIENTO_PX)
        self.ultima = None
        self.numero = 0
        self.objetos = []
        self.ultimo_aviso_sin_imagen = -1e9

    def _parametros(self, imagen):
        alto, ancho = imagen.shape[:2]
        calibracion = self.calibracion or vision.calibracion_aproximada(ancho, alto)
        return calibracion.para(ancho, alto)

    def _analizar(self, imagen, quieto):
        matriz, distorsion = self._parametros(imagen)
        fx, fy, cx, cy = matriz[0, 0], matriz[1, 1], matriz[0, 2], matriz[1, 2]
        marcas = [MarcaVista(m.id, m.distancia, m.rumbo, m.giro, tuple(m.giros))
                  for m in vision.detectar_marcas(imagen, matriz, distorsion, config.LADO_MARCA_CM)]
        detecciones = self.detector.detectar(imagen)
        self.detecciones = detecciones
        if self.suelo.modelo.fotos < config.FOTOS_APRENDER_SUELO:
            if aprender_suelo(self.suelo, imagen, detecciones) and \
                    self.suelo.modelo.fotos == config.FOTOS_APRENDER_SUELO:
                print("[Visión] Color del suelo aprendido.")
        if not quieto:
            self.movimiento.reiniciar()
        objetos = analizar_escena(imagen, fx, fy, cx, cy, self.detector, self.suelo,
                                  self.movimiento if quieto else None, detecciones=detecciones)
        self.objetos = objetos
        return marcas, objetos

    def aprender_suelo_de_nuevo(self):
        """Olvida el color del suelo: lo vuelve a aprender con las próximas imágenes."""
        self.suelo.modelo.olvidar()

    def aprender_suelo_aqui(self):
        """Añade al color del suelo la franja de abajo de la última imagen, si no hay una persona en ella. Cada
        vista de una sala tiene su luz (30/11: en la esquina de Da Vinci el suelo se ve naranja)."""
        if self.ultima is not None:
            aprender_suelo(self.suelo, self.ultima, getattr(self, "detecciones", []))

    async def observar(self, quieto=True):
        imagen, self.numero = await asyncio.to_thread(self.camara.esperar_imagen, 5.0, self.numero)
        instante = asyncio.get_running_loop().time()
        if imagen is None:
            if instante - self.ultimo_aviso_sin_imagen > 10.0:
                print("[Visión] No llega imagen de la cámara: el robot sigue, pero no ve nada.")
                self.ultimo_aviso_sin_imagen = instante
            return Observacion(instante)
        self.ultima = imagen
        marcas, objetos = await asyncio.to_thread(self._analizar, imagen, quieto)
        return Observacion(instante, marcas, objetos)

    async def foto(self, titulo="VIGILANTE", resaltar=None):
        """JPEG de la última imagen con marco de cámara de seguridad y los recuadros de lo detectado."""
        if self.ultima is None:
            return None
        lienzo = Lienzo(self.ultima.copy())
        dibujar_objetos(lienzo, self.objetos, resaltar)
        marco_vigilancia(lienzo, titulo)
        ok, datos = cv2.imencode(".jpg", lienzo.terminar(), [cv2.IMWRITE_JPEG_QUALITY, 90])
        return datos.tobytes() if ok else None

    def cerrar(self):
        self.camara.detener()
