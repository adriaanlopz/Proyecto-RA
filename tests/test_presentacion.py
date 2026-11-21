"""Pruebas de lo que ven las personas: mensajes, plano, fotos, informe de ronda y servidor del visor."""
import asyncio
import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

import numpy as np

from avisos import mensajes
from avisos.informe import generar_informe
from avisos.plano import dibujar_plano
from gemelo.gemelo import Gemelo, Obra
from gemelo.servidor import crear_servidor
from simulador import escenario
from simulador.percepcion_simulada import PercepcionSimulada
from simulador.robot_simulado import RobotSimulado
from vision.overlay import Lienzo, caja_deteccion, marco_vigilancia


def gemelo_de_prueba():
    gemelo = Gemelo(nombre="Museo de prueba", salas=escenario.MUSEO["salas"], paredes=escenario.MUSEO["paredes"])
    gemelo.obras.append(Obra("O1", "Jarrón 1", "jarrón", 0, 150, "Sala 1"))
    gemelo.ronda = 1
    return gemelo


class Mensajes(unittest.TestCase):
    def test_plurales(self):
        self.assertEqual(mensajes.cuantos(1, "obra que falta", "obras que faltan"), "1 obra que falta")
        self.assertEqual(mensajes.cuantos(3, "intruso", "intrusos"), "3 intrusos")

    def test_alerta_en_html_y_en_texto(self):
        gemelo = gemelo_de_prueba()
        anomalia = gemelo.nueva_anomalia("nuevo", "mochila", 380, 70, "", 0.0)
        lugar, coordenadas = mensajes.ubicacion(gemelo, 380, 70)
        texto = mensajes.alerta(anomalia, "mochila", lugar, coordenadas)
        self.assertIn("<b>OBJETO NUEVO · mochila</b>", texto)
        self.assertIn("Sala 2", texto)
        self.assertNotIn("<b>", mensajes.plano(texto))

    def test_resumen(self):
        texto = mensajes.resumen_ronda({"ronda": 2, "nodos": 6, "nuevos": 1, "desaparecidos": 0, "intrusos": 1,
                                        "duracion_s": 125})
        self.assertIn("2 min 05 s", texto)
        self.assertIn("1 objeto nuevo", texto)


class Imagenes(unittest.TestCase):
    def test_plano_con_alerta_y_trayectoria(self):
        gemelo = gemelo_de_prueba()
        anomalia = gemelo.nueva_anomalia("intruso", "persona", 300, 0, "", 0.0)
        png = dibujar_plano(gemelo, marcar=(300, 0), etiqueta="A1 · persona", titulo="A1", subtitulo="Sala 2",
                            trayectoria=[(500, -100), (300, 0), (100, 20)], ronda_recorrido=1,
                            numerar_anomalias=[anomalia])
        self.assertTrue(png.startswith(b"\x89PNG"))

    def test_lienzo_escribe_tildes(self):
        imagen = np.zeros((200, 300, 3), np.uint8)
        lienzo = Lienzo(imagen)
        caja_deteccion(lienzo, (50, 60, 150, 180), "jarrón 0,91 · 1,5 m")
        marco_vigilancia(lienzo, "A1 · Objeto nuevo · Ronda 1")
        resultado = lienzo.terminar()
        self.assertEqual(resultado.shape, (200, 300, 3))
        self.assertGreater(int(resultado.sum()), 0)

    def test_foto_simulada(self):
        mundo = escenario.crear_mundo()
        robot = RobotSimulado(mundo, (300, 0, 0))
        foto = asyncio.run(PercepcionSimulada(mundo, robot).foto("Prueba", "silla"))
        self.assertTrue(foto.startswith(b"\xff\xd8"))


class Informe(unittest.TestCase):
    def test_informe_de_ronda(self):
        carpeta = Path(tempfile.mkdtemp())
        gemelo = gemelo_de_prueba()
        gemelo.nueva_anomalia("desaparecido", "jarrón", 0, 150, "Sala 1 (x = 0,0 m · y = 1,5 m)", 0.0)
        resumen = {"ronda": 1, "nodos": 5, "nuevos": 0, "desaparecidos": 1, "intrusos": 0, "duracion_s": 200,
                   "inicio": 0, "correccion_media_cm": 12.0}
        ruta, datos = generar_informe(gemelo, resumen, carpeta)
        self.assertTrue(ruta.exists())
        html = datos.decode("utf-8")
        self.assertIn("Informe de la ronda 1", html)
        self.assertIn("Obra que falta", html)
        self.assertIn("data:image/png;base64,", html)


class Servidor(unittest.TestCase):
    def test_sirve_gemelo_avisos_e_informes(self):
        carpeta = Path(tempfile.mkdtemp())
        gemelo_de_prueba().guardar(carpeta)
        (carpeta / "avisos").mkdir()
        (carpeta / "avisos" / "A1_foto.jpg").write_bytes(b"\xff\xd8prueba")
        (carpeta / "informes").mkdir()
        (carpeta / "informes" / "ronda_01.html").write_text("<p>hola</p>", encoding="utf-8")
        servidor = crear_servidor(carpeta, puerto=0)
        threading.Thread(target=servidor.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{servidor.server_address[1]}"
        try:
            gemelo = json.loads(urllib.request.urlopen(base + "/gemelo.json").read())
            self.assertEqual(gemelo["nombre"], "Museo de prueba")
            self.assertEqual(urllib.request.urlopen(base + "/avisos/A1_foto.jpg").read(), b"\xff\xd8prueba")
            self.assertEqual(json.loads(urllib.request.urlopen(base + "/informes.json").read()), ["ronda_01.html"])
            with self.assertRaises(urllib.error.HTTPError):
                urllib.request.urlopen(base + "/avisos/no_existe.jpg")
        finally:
            servidor.shutdown()
            servidor.server_close()


if __name__ == "__main__":
    unittest.main()
