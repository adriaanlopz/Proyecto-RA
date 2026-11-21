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

    def test_obras_de_referencia(self):
        self.assertEqual(sorted(o.clase for o in self.gemelo.obras if not o.id.endswith("5")),
                         ["jarrón", "peluche", "planta", "silla"])

    def test_avisa_de_la_mochila_con_su_ubicacion(self):
        nuevas = [a for a in self.gemelo.anomalias if a.tipo == "nuevo"]
        self.assertEqual(len(nuevas), 1)
        mochila = self.mundo.objeto("Mochila")
        self.assertLess(distancia(nuevas[0].x, nuevas[0].y, mochila.x, mochila.y), 40.0)
        self.assertEqual(nuevas[0].sala, "Sala 2")

    def test_aprende_que_la_mochila_es_normal(self):
        self.assertEqual(self.resumenes[0]["nuevos"], 1)
        self.assertEqual(self.resumenes[1]["nuevos"], 0)

    def test_detecta_la_obra_desaparecida_y_ninguna_falsa(self):
        faltan = {a.clase for a in self.gemelo.anomalias if a.tipo == "desaparecido"}
        self.assertEqual(faltan, {"peluche"})

    def test_persigue_al_intruso(self):
        self.assertEqual(self.resumenes[0]["intrusos"], 1)
        self.assertTrue(any(a.tipo == "intruso" for a in self.gemelo.anomalias))

    def test_vuelve_a_la_base(self):
        self.assertTrue(self.ctx.robot.acoplado)
        self.assertTrue((self.carpeta / "gemelo.json").exists())
        self.assertTrue((self.carpeta / "gemelo_ronda_02.json").exists())


if __name__ == "__main__":
    unittest.main()
