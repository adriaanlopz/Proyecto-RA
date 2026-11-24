"""Pruebas de la visión sin nombres: objetos que sobresalen del suelo, su tamaño, el movimiento y la comparación."""
import unittest

import cv2
import numpy as np

from avisos.mensajes import describir, lugar_en_camara, tamano
from vigilancia.anomalias import Acumulador, desaparecidas, es_nuevo
from gemelo.gemelo import Obra
from vision.movimiento import DetectorMovimiento
from vision.percepcion import analizar_escena
from vision.suelo import DetectorSuelo

ALTO, ANCHO = 480, 640
FX = FY = 457.0
CX, CY = 320.0, 240.0
ALTURA = 30.0


def escena(objetos, semilla=1):
    """Pared clara, suelo gris con ruido y objetos (adelante, lateral, ancho, alto en cm, color BGR) apoyados."""
    azar = np.random.default_rng(semilla)
    imagen = np.zeros((ALTO, ANCHO, 3), np.uint8)
    imagen[:] = (215, 220, 225)
    imagen[int(CY + FY * ALTURA / 400):] = (120, 135, 150)
    imagen = np.clip(imagen + azar.normal(0, 6, imagen.shape), 0, 255).astype(np.uint8)
    for z, lateral, ancho, alto, color in objetos:
        base, cima = int(CY + FY * ALTURA / z), int(CY + FY * (ALTURA - alto) / z)
        u, w = CX - FX * lateral / z, FX * ancho / z
        cv2.rectangle(imagen, (int(u - w / 2), cima), (int(u + w / 2), base), color, -1)
    return imagen


class Suelo(unittest.TestCase):
    def setUp(self):
        self.detector = DetectorSuelo()
        self.detector.modelo.aprender(escena([]))

    def test_mide_distancia_rumbo_y_tamano(self):
        bultos = sorted(self.detector.detectar(escena([(150, 0, 30, 10, (40, 40, 200)), (220, 60, 40, 25, (30, 30, 30))]),
                                               FX, FY, CX, CY, ALTURA), key=lambda b: b.adelante)
        self.assertEqual(len(bultos), 2)
        cerca, lejos = bultos
        self.assertAlmostEqual(cerca.adelante, 150, delta=8)
        self.assertAlmostEqual(cerca.ancho_cm, 30, delta=3)
        self.assertAlmostEqual(cerca.alto_cm, 10, delta=3)
        self.assertAlmostEqual(cerca.rumbo, 0, delta=2)
        self.assertAlmostEqual(lejos.adelante, 220, delta=12)
        self.assertAlmostEqual(lejos.ancho_cm, 40, delta=4)
        self.assertGreater(lejos.rumbo, 10)

    def test_suelo_vacio_y_sin_aprender(self):
        self.assertEqual(self.detector.detectar(escena([], semilla=5), FX, FY, CX, CY, ALTURA), [])
        self.assertEqual(DetectorSuelo().detectar(escena([(150, 0, 30, 10, (40, 40, 200))]), FX, FY, CX, CY, ALTURA), [])

    def test_la_pared_tapada_por_un_objeto_no_es_un_objeto(self):
        detector = DetectorSuelo(alto_min_cm=5.0)
        detector.modelo.aprender(escena([]))
        pared = (230, 0, 400, 30, (200, 210, 215))
        rodapie = (180, -60, 40, 2, (60, 60, 60))
        bultos = detector.detectar(escena([pared, rodapie, (150, 0, 30, 25, (40, 40, 200))]), FX, FY, CX, CY, ALTURA)
        self.assertEqual(len(bultos), 1)
        self.assertAlmostEqual(bultos[0].adelante, 150, delta=8)

    def test_ignora_lo_cortado_por_el_borde(self):
        self.assertEqual(self.detector.detectar(escena([(150, 85, 40, 10, (40, 40, 200))]), FX, FY, CX, CY, ALTURA), [])

    def test_escena_completa_con_movimiento(self):
        movimiento = DetectorMovimiento()
        quieto = escena([(150, 0, 30, 10, (40, 40, 200))], semilla=2)
        self.assertEqual(analizar_escena(quieto, FX, FY, CX, CY, None, self.detector, movimiento, ALTURA, 0.0)[0].clase,
                         "objeto")
        movido = escena([(150, 0, 30, 10, (40, 40, 200)), (180, -40, 34, 9, (60, 60, 60))], semilla=2)
        objetos = analizar_escena(movido, FX, FY, CX, CY, None, self.detector, movimiento, ALTURA, 0.0)
        self.assertEqual(sorted(o.en_movimiento for o in objetos), [False, True])


class Movimiento(unittest.TestCase):
    def test_un_cambio_local_si_y_un_cambio_de_luz_no(self):
        detector = DetectorMovimiento()
        fondo = np.full((ALTO, ANCHO, 3), 120, np.uint8)
        detector.detectar(fondo)
        con_algo = fondo.copy()
        cv2.rectangle(con_algo, (300, 300), (360, 340), (20, 20, 20), -1)
        self.assertEqual(len(detector.detectar(con_algo)), 1)
        self.assertEqual(detector.detectar(np.full((ALTO, ANCHO, 3), 200, np.uint8)), [])


class ComparacionSinNombre(unittest.TestCase):
    def test_lo_que_cuenta_es_el_sitio(self):
        acumulador = Acumulador(40)
        acumulador.anadir("móvil", 100, 100, ancho=30, alto=20)
        acumulador.anadir("mando", 108, 96, ancho=34, alto=22)
        self.assertEqual(len(acumulador.objetos), 1)
        self.assertAlmostEqual(acumulador.objetos[0].ancho, 32)
        obras = [Obra("O1", "Obra 1", "objeto", 110, 100), Obra("O2", "Obra 2", "objeto", 300, 0)]
        self.assertFalse(es_nuevo(acumulador.objetos[0], obras, 40))
        self.assertEqual([o.id for o in desaparecidas(obras, acumulador.objetos, 40)], ["O2"])

    def test_textos(self):
        self.assertEqual(tamano(32.4, 45.2), "32 × 45 cm")
        self.assertEqual(tamano(32), "32 cm de ancho")
        self.assertEqual(describir("objeto", 32, 45), "objeto de unos 32 × 45 cm")
        self.assertEqual(describir("objeto", en_movimiento=True), "objeto en movimiento")
        self.assertEqual(describir("movimiento"), "algo que se mueve")
        self.assertEqual(lugar_en_camara(140, 12), "a 1,4 m, 12° a la izquierda")
        self.assertEqual(lugar_en_camara(90, -2), "a 0,9 m, de frente")


if __name__ == "__main__":
    unittest.main()
