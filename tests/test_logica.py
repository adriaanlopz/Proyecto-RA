"""Pruebas de la lógica pura: geometría, grafo, SLAM, vigilancia, persecución, cámara y Telegram."""
import math
import unittest

from avisos.telegram import interpretar_actualizacion, teclado
from gemelo.gemelo import Gemelo, Obra
from mapa.grafo import Grafo, Nodo
from mapa.localizador import Localizador
from mapa.slam import SlamTopologico
from nucleo.geometria import marca_en_mapa, normalizar_angulo, pose_desde_marca, punto_visto_en_mapa
from nucleo.tipos import MarcaVista, ObjetoVisto, Pose
from persecucion.protocolo import EstadoPersecucion, Parametros, ProtocoloPersecucion
from robot.piloto import ley_de_control
from vigilancia.anomalias import Acumulador, desaparecidas, es_nuevo
from vigilancia.localizacion import describir_ubicacion, posicion_objeto
from vision.geometria_camara import distancia_suelo, medir_objeto


class Geometria(unittest.TestCase):
    def test_normalizar(self):
        self.assertEqual(normalizar_angulo(190), -170)
        self.assertEqual(normalizar_angulo(-180), 180)

    def test_marca_ida_y_vuelta(self):
        robot = Pose(100.0, 50.0, 30.0)
        marca = MarcaVista(1, 150.0, 12.0, -20.0)
        mx, my, mt = marca_en_mapa(robot, marca, 10.0)
        recuperada = pose_desde_marca(marca, mx, my, mt, 10.0)
        self.assertAlmostEqual(recuperada.x, robot.x, places=6)
        self.assertAlmostEqual(recuperada.y, robot.y, places=6)
        self.assertAlmostEqual(recuperada.theta, robot.theta, places=6)

    def test_punto_a_la_izquierda(self):
        x, y = punto_visto_en_mapa(Pose(0, 0, 0), 100.0, 90.0, 0.0)
        self.assertAlmostEqual(x, 0.0, places=6)
        self.assertAlmostEqual(y, 100.0, places=6)

    def test_localizador_corrige(self):
        loc = Localizador()
        loc.fijar(Pose(0, 0, 90), Pose(0, 0, 0))
        self.assertAlmostEqual(loc.a_mapa(Pose(0, 100, 90)).x, 100.0, places=6)
        self.assertIsNotNone(loc.corregir(Pose(0, 100, 90), Pose(110, 5, 2)))
        self.assertIsNone(loc.corregir(Pose(0, 100, 90), Pose(400, 0, 0)))


class GrafoYSlam(unittest.TestCase):
    def grafo(self):
        g = Grafo()
        for nombre, x, y in (("A", 0, 0), ("B", 100, 0), ("C", 100, 100), ("D", 0, 100)):
            g.anadir_nodo(Nodo(nombre, x, y))
        for a, b in (("A", "B"), ("B", "C"), ("C", "D"), ("D", "A")):
            g.anadir_arista(a, b)
        return g

    def test_dijkstra_y_bloqueo(self):
        g = self.grafo()
        self.assertEqual(g.dijkstra("A", "C")[1], 200)
        g.bloquear("A", "B")
        self.assertEqual(g.dijkstra("A", "B")[0], ["A", "D", "C", "B"])

    def test_recorrido_visita_todos(self):
        self.assertEqual(sorted(self.grafo().recorrido_ronda("A")), ["B", "C", "D"])

    def test_cierre_de_bucle_reduce_el_error(self):
        g = Grafo()
        reales = {"BASE": (0, 0), "N1": (200, 0), "N2": (200, 200), "N3": (0, 200)}
        deriva = {"BASE": (0, 0), "N1": (205, 3), "N2": (214, 209), "N3": (12, 220)}
        for n, (x, y) in deriva.items():
            g.anadir_nodo(Nodo(n, x, y))
        slam = SlamTopologico(g, peso_odometria=1.0, peso_camara=4.0)
        orden = ["BASE", "N1", "N2", "N3"]
        for a, b in zip(orden, orden[1:]):
            slam.anadir_odometria(a, b, deriva[b][0] - deriva[a][0], deriva[b][1] - deriva[a][1])
        slam.anadir_vista("N3", "BASE", 0 - 0, -200)
        antes = math.dist(deriva["N3"], reales["N3"])
        slam.optimizar()
        despues = math.dist((g.nodos["N3"].x, g.nodos["N3"].y), reales["N3"])
        self.assertLess(despues, antes)


class Vigilancia(unittest.TestCase):
    def test_acumulador_y_comparacion(self):
        acumulador = Acumulador(40)
        acumulador.anadir("mochila", 100, 100)
        acumulador.anadir("mochila", 110, 95)
        acumulador.anadir("silla", 300, 0)
        self.assertEqual(len(acumulador.objetos), 2)
        obras = [Obra("O1", "Silla", "silla", 305, 5), Obra("O2", "Jarrón", "jarrón", 0, 0)]
        mochila = acumulador.objetos[0]
        self.assertTrue(es_nuevo(mochila, obras, 40))
        self.assertEqual([o.id for o in desaparecidas(obras, acumulador.objetos, 40)], ["O2"])

    def test_posicion_y_descripcion(self):
        gemelo = Gemelo(salas=[{"nombre": "Sala 1", "x0": 0, "y0": 0, "x1": 500, "y1": 500}])
        gemelo.obras.append(Obra("O1", "Jarrón", "jarrón", 200, 100, "Sala 1"))
        x, y = posicion_objeto(Pose(100, 100, 0), ObjetoVisto("mochila", 0.0, 90.0), 10.0)
        self.assertAlmostEqual(x, 200.0)
        texto = describir_ubicacion(gemelo, 280, 100)
        self.assertIn("Sala 1", texto)
        self.assertIn("0,8 m de «Jarrón»", texto)


class Camara(unittest.TestCase):
    def test_distancia_al_suelo(self):
        d, rumbo = distancia_suelo(320, 240 + 300, 320, 240, 600, 600, 30.0)
        self.assertAlmostEqual(d, 60.0, places=6)
        self.assertAlmostEqual(rumbo, 0.0, places=6)
        self.assertIsNone(distancia_suelo(320, 200, 320, 240, 600, 600, 30.0))

    def test_objeto_por_altura_si_no_toca_el_suelo(self):
        rumbo, d = medir_objeto((300, 100, 340, 200), "persona", 320, 240, 600, 600, 30.0)
        self.assertAlmostEqual(d, 600 * 170 / 100)


class Persecucion(unittest.TestCase):
    def test_confirma_sigue_y_termina_por_tiempo(self):
        p = ProtocoloPersecucion(Parametros(imagenes_confirmacion=3, tiempo_max_s=10), 0.0)
        for i in range(3):
            comando = p.actualizar(0.1 * i, (10.0, 300.0))
        self.assertEqual(comando.estado, EstadoPersecucion.SIGUIENDO)
        self.assertIn("inicio", comando.avisos)
        comando = p.actualizar(1.0, (10.0, 300.0))
        self.assertGreater(comando.v, 0)
        self.assertGreater(comando.w, 0)
        comando = p.actualizar(1.1, (0.0, 60.0))
        self.assertEqual(comando.v, 0.0)
        comando = p.actualizar(11.0, (0.0, 300.0))
        self.assertEqual(comando.motivo_fin, "tiempo")

    def test_pierde_busca_y_abandona(self):
        p = ProtocoloPersecucion(Parametros(imagenes_confirmacion=1, tiempo_perdido_s=2, velocidad_busqueda=90), 0.0)
        p.actualizar(0.0, (-20.0, 200.0))
        self.assertEqual(p.actualizar(3.0, None).estado, EstadoPersecucion.BUSCANDO)
        self.assertLess(p.actualizar(4.0, None).w, 0)
        self.assertEqual(p.actualizar(8.0, None).motivo_fin, "perdido")

    def test_descarta_falsa_alarma_y_respeta_la_zona(self):
        p = ProtocoloPersecucion(Parametros(imagenes_confirmacion=5), 0.0)
        p.actualizar(0.0, (0.0, 200.0))
        self.assertEqual(p.actualizar(3.0, None).motivo_fin, "descartado")
        p = ProtocoloPersecucion(Parametros(imagenes_confirmacion=1), 0.0)
        p.actualizar(0.0, (0.0, 200.0))
        self.assertEqual(p.actualizar(0.5, (0.0, 200.0), dentro_de_zona=False).motivo_fin, "zona")


class Piloto(unittest.TestCase):
    def test_frena_ante_un_obstaculo(self):
        libre = [math.inf] * 7
        v_libre, _, _ = ley_de_control(Pose(0, 0, 0), 200, 0, libre, 20)
        obstaculo = [math.inf, math.inf, math.inf, 15.0, math.inf, math.inf, math.inf]
        v_obst, _, delante = ley_de_control(Pose(0, 0, 0), 200, 0, obstaculo, 20)
        self.assertEqual(v_libre, 20)
        self.assertLess(v_obst, v_libre)
        self.assertEqual(delante, 15.0)

    def test_gira_hacia_la_meta_aunque_tenga_paredes_al_lado(self):
        # Sala de Da Vinci: meta detrás y pared a 5 cm a la izquierda. Antes la repulsión anulaba el giro.
        paredes = [math.inf, math.inf, math.inf, 10.0, 12.0, 6.0, 5.0]
        v, w, _ = ley_de_control(Pose(0, 0, -90), 0, 100, paredes, 15)
        self.assertEqual(v, 0.0)
        self.assertGreaterEqual(abs(w), 39.0)

    def test_pasillo_estrecho_no_cuenta_como_obstaculo_delante(self):
        # Paredes paralelas a 8 cm de cada lado del robot (pasillo de 50 cm): lo ven los IR de los lados.
        lado = 25.0
        ir = [lado / math.sin(math.radians(abs(a))) - 17.0 if abs(a) >= 50 else math.inf
              for a in (-75.0, -50.0, -25.0, 0.0, 25.0, 50.0, 75.0)]
        v, _, delante = ley_de_control(Pose(0, 0, 0), 200, 0, ir, 15)
        self.assertEqual(delante, math.inf)
        self.assertEqual(v, 15)

    def test_rodea_un_obstaculo_que_tiene_justo_delante(self):
        import asyncio
        from mapa.localizador import Localizador
        from robot import piloto
        from simulador.mundo import Mundo, ObjetoMundo
        from simulador.robot_simulado import RobotSimulado

        for lado in (-12.0, -8.0, 0.0, 8.0, 12.0):
            for radio in (12.0, 15.0, 20.0):
                mundo = Mundo([], [], [ObjetoMundo("Cubo", "cubo", 80.0, lado, radio=radio)])
                robot = RobotSimulado(mundo, deriva_distancia=0.0, deriva_giro=0.0)
                localizador = Localizador()

                async def ir():
                    localizador.fijar(await robot.leer_pose(), Pose(0.0, 0.0, 0.0))
                    return await piloto.ir_a(robot, localizador, 160.0, 0.0)

                caso = f"obstáculo de radio {radio} cm desplazado {lado} cm"
                self.assertEqual(asyncio.run(ir()), piloto.OK, caso)
                self.assertFalse(robot.choque, caso)
                self.assertLess(math.hypot(robot.real.x - 160.0, robot.real.y), 15.0, caso)


class Telegram(unittest.TestCase):
    def test_botones_y_respuesta(self):
        botones = teclado("A3")["inline_keyboard"][0]
        self.assertEqual([b["callback_data"] for b in botones], ["atendida|A3", "normal|A3"])
        actualizacion = {"update_id": 1, "callback_query": {"id": "9", "data": "normal|A3", "from": {"first_name": "Ana"}}}
        self.assertEqual(interpretar_actualizacion(actualizacion), ("A3", "normal", "Ana", "9"))
        self.assertIsNone(interpretar_actualizacion({"update_id": 2, "message": {"text": "hola"}}))


class Zona(unittest.TestCase):
    def setUp(self):
        self.gemelo = Gemelo(salas=[{"nombre": "Sala 1", "x0": 0, "y0": -100, "x1": 300, "y1": 100}])

    def test_ignora_lo_que_esta_fuera_del_museo(self):
        import config
        from nucleo.tipos import Observacion
        from vigilancia.zona import intrusos_en_zona, objetos_vigilados
        robot = Pose(250, 0, 0)
        observacion = Observacion(0.0, [], [
            ObjetoVisto("persona", 0.0, 30.0),
            ObjetoVisto("persona", 0.0, 200.0),
            ObjetoVisto("mochila", 0.0, 20.0),
            ObjetoVisto("mochila", 0.0, 300.0),
        ])
        dentro = intrusos_en_zona(self.gemelo, robot, observacion)
        self.assertEqual(len(dentro), 1)
        self.assertAlmostEqual(dentro[0][1][0], 250.0 + 30.0 + config.CAMARA_A_CENTRO_CM)
        self.assertEqual(len(objetos_vigilados(self.gemelo, robot, observacion)), 1)

    def test_marcas_propias_y_clases_ignoradas(self):
        import config
        from nucleo.tipos import Observacion
        from vigilancia.zona import marca_propia, objetos_vigilados
        self.assertTrue(marca_propia(3))
        self.assertFalse(marca_propia(42))
        anterior = config.CLASES_IGNORADAS
        config.CLASES_IGNORADAS = ("silla",)
        try:
            observacion = Observacion(0.0, [], [ObjetoVisto("silla", 0.0, 50.0), ObjetoVisto("jarrón", 0.0, 50.0)])
            vigilados = objetos_vigilados(self.gemelo, Pose(100, 0, 0), observacion)
            self.assertEqual([o.clase for o, _ in vigilados], ["jarrón"])
        finally:
            config.CLASES_IGNORADAS = anterior


if __name__ == "__main__":
    unittest.main()
