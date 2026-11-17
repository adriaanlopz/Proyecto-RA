import json
import math
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path

import cv2
import numpy as np

CARPETA = Path(__file__).resolve().parent
DICCIONARIO = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)


def cargar_config(ruta=CARPETA / "config_vision.json"):
    with open(ruta, encoding="utf-8") as f:
        return json.load(f)


def marcas_del_mapa(cfg):
    mapa = {}
    for clave, m in cfg.get("marcas", {}).items():
        if None not in (m.get("x"), m.get("y"), m.get("theta")):
            mapa[int(clave)] = m
    return mapa


def nombre_marca(cfg, id_marca):
    return cfg.get("marcas", {}).get(str(id_marca), {}).get("nombre", f"id {id_marca}")


def normalizar_angulo(grados):
    grados = (grados + 180) % 360 - 180
    return 180 if grados == -180 else grados


def leer_imagen(ruta):
    datos = np.fromfile(str(ruta), dtype=np.uint8)
    return cv2.imdecode(datos, cv2.IMREAD_COLOR) if datos.size else None


def guardar_imagen(ruta, imagen):
    ok, datos = cv2.imencode(Path(ruta).suffix or ".png", imagen)
    if ok:
        datos.tofile(str(ruta))
    return ok


def para_mostrar(imagen, ancho_max=1280):
    alto, ancho = imagen.shape[:2]
    if ancho <= ancho_max:
        return imagen
    escala = ancho_max / ancho
    return cv2.resize(imagen, (ancho_max, round(alto * escala)), interpolation=cv2.INTER_AREA)


class CamaraMovil:
    def __init__(self, fuente, espera_reconexion=1.0):
        self.fuente = int(fuente) if str(fuente).isdigit() else str(fuente)
        self.espera_reconexion = espera_reconexion
        self._cerrojo = threading.Lock()
        self._imagen = None
        self._instante = 0.0
        self._numero = 0
        self._activa = False
        self._hilo = None

    def iniciar(self):
        self._activa = True
        self._hilo = threading.Thread(target=self._bucle, daemon=True)
        self._hilo.start()
        return self

    def _bucle(self):
        captura = None
        while self._activa:
            if captura is None:
                captura = cv2.VideoCapture(self.fuente)
                if not captura.isOpened():
                    captura.release()
                    captura = None
                    time.sleep(self.espera_reconexion)
                    continue
            ok, imagen = captura.read()
            if not ok:
                captura.release()
                captura = None
                time.sleep(self.espera_reconexion)
                continue
            with self._cerrojo:
                self._imagen = imagen
                self._instante = time.monotonic()
                self._numero += 1
        if captura is not None:
            captura.release()

    def ultima(self):
        with self._cerrojo:
            if self._imagen is None:
                return None, None, 0
            return self._imagen.copy(), time.monotonic() - self._instante, self._numero

    def esperar_imagen(self, tiempo_max=10.0, posterior_a=0):
        limite = time.monotonic() + tiempo_max
        while time.monotonic() < limite:
            imagen, _, numero = self.ultima()
            if imagen is not None and numero > posterior_a:
                return imagen, numero
            time.sleep(0.01)
        return None, posterior_a

    def detener(self):
        self._activa = False
        if self._hilo is not None:
            self._hilo.join(timeout=3)

    def __enter__(self):
        return self.iniciar()

    def __exit__(self, *_):
        self.detener()


@dataclass
class Calibracion:
    matriz: np.ndarray
    distorsion: np.ndarray
    ancho: int
    alto: int
    error_rms: float

    def para(self, ancho, alto):
        if (ancho, alto) == (self.ancho, self.alto):
            return self.matriz, self.distorsion
        sx, sy = ancho / self.ancho, alto / self.alto
        matriz = self.matriz.copy()
        matriz[0, 0] *= sx
        matriz[0, 2] *= sx
        matriz[1, 1] *= sy
        matriz[1, 2] *= sy
        return matriz, self.distorsion

    @property
    def aproximada(self):
        return self.error_rms < 0


def calibracion_aproximada(ancho, alto):
    f = 0.75 * ancho
    matriz = np.array([[f, 0, ancho / 2], [0, f, alto / 2], [0, 0, 1]], dtype=np.float64)
    return Calibracion(matriz, np.zeros(5), ancho, alto, -1.0)


def guardar_calibracion(cal, ruta):
    datos = {
        "ancho": cal.ancho,
        "alto": cal.alto,
        "error_rms_px": cal.error_rms,
        "matriz": cal.matriz.tolist(),
        "distorsion": cal.distorsion.ravel().tolist(),
    }
    with open(ruta, "w", encoding="utf-8") as f:
        json.dump(datos, f, indent=2)


def cargar_calibracion(ruta):
    ruta = Path(ruta)
    if not ruta.exists():
        return None
    with open(ruta, encoding="utf-8") as f:
        d = json.load(f)
    return Calibracion(np.array(d["matriz"], dtype=np.float64), np.array(d["distorsion"], dtype=np.float64),
                       int(d["ancho"]), int(d["alto"]), float(d["error_rms_px"]))


def buscar_tablero(gris, esquinas_internas):
    banderas = cv2.CALIB_CB_ADAPTIVE_THRESH + cv2.CALIB_CB_NORMALIZE_IMAGE + cv2.CALIB_CB_FAST_CHECK
    ok, puntos = cv2.findChessboardCorners(gris, tuple(esquinas_internas), banderas)
    if not ok:
        return None
    criterio = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 30, 0.001)
    return cv2.cornerSubPix(gris, puntos, (11, 11), (-1, -1), criterio)


def calibrar_desde_fotos(rutas, esquinas_internas, lado_cuadro_mm, minimo=8):
    columnas, filas = esquinas_internas
    patron = np.zeros((columnas * filas, 3), np.float32)
    patron[:, :2] = np.mgrid[0:columnas, 0:filas].T.reshape(-1, 2) * (lado_cuadro_mm / 10.0)
    puntos_objeto, puntos_imagen, tamano = [], [], None
    for ruta in rutas:
        imagen = leer_imagen(ruta)
        if imagen is None:
            continue
        gris = cv2.cvtColor(imagen, cv2.COLOR_BGR2GRAY)
        if tamano is None:
            tamano = gris.shape[::-1]
        elif gris.shape[::-1] != tamano:
            continue
        puntos = buscar_tablero(gris, esquinas_internas)
        if puntos is not None:
            puntos_objeto.append(patron)
            puntos_imagen.append(puntos)
    if len(puntos_imagen) < minimo:
        raise ValueError(f"Solo hay {len(puntos_imagen)} fotos con el tablero detectado; hacen falta al menos {minimo}.")
    rms, matriz, distorsion, _, _ = cv2.calibrateCamera(puntos_objeto, puntos_imagen, tamano, None, None)
    return Calibracion(matriz, distorsion, tamano[0], tamano[1], float(rms)), len(puntos_imagen)


def _crear_detector():
    parametros = cv2.aruco.DetectorParameters()
    parametros.cornerRefinementMethod = cv2.aruco.CORNER_REFINE_SUBPIX
    return cv2.aruco.ArucoDetector(DICCIONARIO, parametros)


DETECTOR = _crear_detector()


@dataclass
class Marca:
    id: int
    distancia: float
    rumbo: float
    giro: float
    x: float
    z: float
    esquinas: np.ndarray
    rvec: np.ndarray
    tvec: np.ndarray
    giros: list = field(default_factory=list)


def _giro(rvec):
    r, _ = cv2.Rodrigues(rvec)
    return math.degrees(math.atan2(r[0, 2], -r[2, 2]))


def detectar_marcas(imagen, matriz, distorsion, lado_cm):
    gris = cv2.cvtColor(imagen, cv2.COLOR_BGR2GRAY) if imagen.ndim == 3 else imagen
    esquinas, ids, _ = DETECTOR.detectMarkers(gris)
    if ids is None:
        return []
    m = lado_cm / 2
    objeto = np.array([[-m, m, 0], [m, m, 0], [m, -m, 0], [-m, -m, 0]], dtype=np.float32)
    marcas = []
    for c, id_marca in zip(esquinas, ids.ravel()):
        n, rvecs, tvecs, _ = cv2.solvePnPGeneric(objeto, c.reshape(4, 2), matriz, distorsion,
                                                 flags=cv2.SOLVEPNP_IPPE_SQUARE)
        if not n:
            continue
        rvec, tvec = rvecs[0], tvecs[0]
        x, z = float(tvec[0, 0]), float(tvec[2, 0])
        marcas.append(Marca(int(id_marca), math.hypot(x, z), math.degrees(math.atan2(-x, z)), _giro(rvec),
                            x, z, c, rvec, tvec, [_giro(r) for r in rvecs]))
    return marcas


def pose_robot(marca, en_mapa, camara_a_centro_cm, theta_aprox=None, margen_giro=20.0):
    giro = marca.giro
    if theta_aprox is not None and len(marca.giros) > 1:
        def desvio(g):
            return abs(normalizar_angulo(en_mapa["theta"] + 180 - g - theta_aprox))
        alternativa = min(marca.giros[1:], key=desvio)
        if desvio(giro) > margen_giro and desvio(alternativa) < desvio(giro):
            giro = alternativa
    theta = normalizar_angulo(en_mapa["theta"] + 180 - giro)
    t = math.radians(theta)
    fx, fy = math.cos(t), math.sin(t)
    dx, dy = math.sin(t), -math.cos(t)
    x_cam = en_mapa["x"] - (marca.z * fx + marca.x * dx)
    y_cam = en_mapa["y"] - (marca.z * fy + marca.x * dy)
    return x_cam - camara_a_centro_cm * fx, y_cam - camara_a_centro_cm * fy, theta


def mirar(camara, calibracion, lado_cm, fotos=5, tiempo_max=5.0):
    vistas = {}
    _, _, numero = camara.ultima()
    limite = time.monotonic() + tiempo_max
    tomadas = 0
    while tomadas < fotos:
        resto = limite - time.monotonic()
        if resto <= 0:
            break
        imagen, numero = camara.esperar_imagen(resto, numero)
        if imagen is None:
            break
        matriz, distorsion = calibracion.para(imagen.shape[1], imagen.shape[0])
        for marca in detectar_marcas(imagen, matriz, distorsion, lado_cm):
            vistas.setdefault(marca.id, []).append(marca)
        tomadas += 1
    minimo = max(1, tomadas // 2)
    return {i: sorted(ms, key=lambda m: m.distancia)[len(ms) // 2] for i, ms in vistas.items() if len(ms) >= minimo}


def anotar(imagen, marcas, matriz, distorsion, lado_cm, cfg=None, poses=None, edad=None):
    salida = imagen.copy()
    if marcas:
        cv2.aruco.drawDetectedMarkers(salida, [m.esquinas for m in marcas], np.array([[m.id] for m in marcas]))
    lineas = []
    for m in marcas:
        cv2.drawFrameAxes(salida, matriz, distorsion, m.rvec, m.tvec, lado_cm * 0.5)
        nombre = nombre_marca(cfg or {}, m.id)
        lineas.append(f"{nombre} (id {m.id})  d {m.distancia:.1f} cm  rumbo {m.rumbo:+.1f}  phi {m.giro:+.1f}")
        if poses and m.id in poses:
            x, y, th = poses[m.id]
            lineas.append(f"   robot: x {x:.1f} cm  y {y:.1f} cm  theta {th:.1f}")
    if edad is not None:
        lineas.append(f"retardo {edad * 1000:.0f} ms")
    escala = max(0.6, salida.shape[1] / 1600)
    for i, texto in enumerate(lineas):
        y = int((30 + 32 * i) * escala)
        cv2.putText(salida, texto, (12, y), cv2.FONT_HERSHEY_SIMPLEX, 0.7 * escala, (0, 0, 0), int(5 * escala), cv2.LINE_AA)
        cv2.putText(salida, texto, (12, y), cv2.FONT_HERSHEY_SIMPLEX, 0.7 * escala, (255, 255, 255), int(2 * escala), cv2.LINE_AA)
    return salida
