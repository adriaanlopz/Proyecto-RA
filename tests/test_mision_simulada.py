"""Prueba de integración: la misión completa en el museo simulado (mapeo y dos rondas)."""
import asyncio
import tempfile
import unittest
from pathlib import Path

from mision.mision import Mision, contexto_simulado
from nucleo.geometria import distancia
from simulador.evaluacion import error_del_mapa


class MisionSimulada(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.carpeta = Path(tempfile.mkdtemp())
        cls.ctx, cls.mundo = contexto_simulado(cls.carpeta, respuestas_automaticas={"nuevo": "normal"}, silencioso=True)
        cls.resumenes = asyncio.run(Mision(cls.ctx, rondas=2).ejecutar())
        cls.gemelo = cls.ctx.gemelo

    def test_mapea_todas_las_marcas_con_poco_error(self):
        errores = error_del_mapa(self.gemelo, self.mundo)
        self.assertEqual(errores["marcas_encontradas"], errores["marcas_totales"])
        self.assertLess(errores["marca_media"], 25.0)

    def test_obras_de_referencia_sin_nombre_y_con_tamano(self):
        obras = [o for o in self.gemelo.obras if not o.id.endswith("5")]
        reales = ["Jarrón", "Planta", "Silla", "Escultura"]
        cercana = [min(reales, key=lambda n: distancia(o.x, o.y, self.mundo.objeto(n).x, self.mundo.objeto(n).y))
                   for o in obras]
        self.assertEqual(sorted(cercana), sorted(reales))
        for obra, nombre in zip(obras, cercana):
            real = self.mundo.objeto(nombre)
            self.assertLess(distancia(obra.x, obra.y, real.x, real.y), 40.0)
            self.assertTrue(obra.nombre.startswith("Obra "))
            self.assertIsNotNone(obra.ancho)

    def test_avisa_de_la_mochila_con_su_ubicacion_y_tamano(self):
        nuevas = [a for a in self.gemelo.anomalias if a.tipo == "nuevo"]
        self.assertEqual(len(nuevas), 1)
        mochila = self.mundo.objeto("Mochila")
        self.assertLess(distancia(nuevas[0].x, nuevas[0].y, mochila.x, mochila.y), 40.0)
        self.assertEqual(nuevas[0].sala, "Sala 2")
        self.assertAlmostEqual(nuevas[0].ancho, 32, delta=6)
        self.assertIn("objeto de unos", nuevas[0].que)

    def test_aprende_que_la_mochila_es_normal(self):
        self.assertEqual(self.resumenes[0]["nuevos"], 1)
        self.assertEqual(self.resumenes[1]["nuevos"], 0)

    def test_detecta_la_obra_desaparecida_y_ninguna_falsa(self):
        faltan = [a for a in self.gemelo.anomalias if a.tipo == "desaparecido"]
        self.assertEqual(len(faltan), 1)
        escultura = self.mundo.objeto("Escultura")
        self.assertLess(distancia(faltan[0].x, faltan[0].y, escultura.x, escultura.y), 40.0)

    def test_persigue_al_intruso(self):
        self.assertEqual(self.resumenes[0]["intrusos"], 1)
        self.assertTrue(any(a.tipo == "intruso" for a in self.gemelo.anomalias))

    def test_vuelve_a_la_base(self):
        self.assertTrue(self.ctx.robot.acoplado)
        self.assertTrue((self.carpeta / "gemelo.json").exists())
        self.assertTrue((self.carpeta / "gemelo_ronda_02.json").exists())


class IntrusoSinNombre(unittest.TestCase):
    """Otro robot: no es una persona, así que se detecta por el movimiento y se sigue por su posición."""

    def test_sigue_a_un_robot(self):
        ctx, mundo = contexto_simulado(Path(tempfile.mkdtemp()), respuestas_automaticas={"nuevo": "normal"},
                                       silencioso=True)
        mundo.intruso.clase = "robot"
        asyncio.run(Mision(ctx, rondas=1).ejecutar())
        intrusos = [a for a in ctx.gemelo.anomalias if a.tipo == "intruso"]
        self.assertEqual(len(intrusos), 1)
        self.assertEqual(intrusos[0].que, "objeto en movimiento")
        self.assertGreater(len(intrusos[0].trayectoria), 10)


if __name__ == "__main__":
    unittest.main()
