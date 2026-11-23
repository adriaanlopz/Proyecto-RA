"""Mapeo autónomo (SLAM topológico por fronteras).

  1. En cada nodo, barrido de 360°: las marcas no visitadas son fronteras; las ya visitadas, medidas para el
     cierre de bucle; los objetos quietos, candidatos a obras de referencia.
  2. Va a la frontera más cercana, se coloca delante de su marca y crea el nodo y la arista recorrida.
  3. Repite hasta que no quedan fronteras. Al final optimiza el mapa y guarda las obras de referencia.
"""
import config
from avisos import mensajes
from mapa.grafo import Nodo
from nucleo.geometria import distancia, marca_en_mapa, normalizar_angulo, pose_desde_marca, punto_ante_marca
from nucleo.tipos import Pose
from mision.acciones import barrido, ir_a_nodo, ir_a_punto, ver_marca
from robot import piloto
from vigilancia.anomalias import Acumulador
from vigilancia.zona import en_zona, marca_propia, objetos_vigilados


def _media(estimaciones):
    n = len(estimaciones)
    return (sum(e[0] for e in estimaciones) / n, sum(e[1] for e in estimaciones) / n, estimaciones[-1][2])


class Exploracion:
    def __init__(self, ctx):
        self.ctx = ctx
        self.pendientes = {}
        self.fallidas = set()
        self.referencia = Acumulador(config.RADIO_MISMO_OBJETO_CM)
        self.cierres = 0

    async def _crear_base(self):
        pose = await self.ctx.pose()
        self.ctx.grafo.anadir_nodo(Nodo("BASE", pose.x, pose.y, pose.theta, sala=self.ctx.gemelo.sala_de(pose.x, pose.y)))
        self.ctx.nodo_actual = "BASE"

    def _procesar_vistas(self, vistas):
        """Anota fronteras, medidas de cierre de bucle y objetos de un barrido. Devuelve los rumbos medidos."""
        ctx, grafo, slam = self.ctx, self.ctx.grafo, self.ctx.slam
        actual = ctx.nodo_actual
        rumbos = []
        for pose, observacion in vistas:
            for marca in observacion.marcas:
                if not marca_propia(marca.id):
                    continue
                mx, my, mt = marca_en_mapa(pose, marca, config.CAMARA_A_CENTRO_CM)
                if not en_zona(ctx.gemelo, (mx, my), margen=80.0):
                    continue
                base = grafo.nodos["BASE"]
                if marca.id == config.MARCA_BASE and actual == "BASE" and base.marca is None:
                    base.marca, base.marca_x, base.marca_y, base.marca_theta = marca.id, mx, my, mt
                    slam.offsets_marca["BASE"] = (mx - base.x, my - base.y)
                    continue
                conocido = grafo.nodo_de_marca(marca.id)
                if conocido is None:
                    self.pendientes.setdefault(marca.id, []).append((mx, my, mt, actual, marca.distancia))
                elif conocido.nombre != actual:
                    if slam.es_cierre_de_bucle(actual, conocido.nombre):
                        self.cierres += 1
                    slam.anadir_vista(actual, conocido.nombre, mx - pose.x, my - pose.y)
                    grafo.anadir_arista(actual, conocido.nombre)
                    real = pose_desde_marca(marca, conocido.marca_x, conocido.marca_y, conocido.marca_theta,
                                            config.CAMARA_A_CENTRO_CM, theta_aprox=pose.theta)
                    rumbos.append(normalizar_angulo(real.theta - pose.theta))
            for objeto, punto in objetos_vigilados(ctx.gemelo, pose, observacion):
                self.referencia.anadir(objeto.clase, *punto, ancho=objeto.ancho_cm, alto=objeto.alto_cm)
        return rumbos

    async def _corregir_rumbo(self, rumbos):
        """Corrige la orientación con las marcas ya conocidas vistas en el barrido (media de los desvíos)."""
        if not rumbos:
            return
        desvio = sorted(rumbos)[len(rumbos) // 2]
        if abs(desvio) < 1.0 or abs(desvio) > 25.0:
            return
        odo = await self.ctx.robot.leer_pose()
        pose = self.ctx.localizador.a_mapa(odo)
        self.ctx.localizador.corregir(odo, Pose(pose.x, pose.y, normalizar_angulo(pose.theta + desvio)))
        self.ctx.log(f"Rumbo corregido {desvio:+.1f}° con marcas conocidas.", "tenue")

    async def _optimizar(self):
        ctx = self.ctx
        correccion, residuo = ctx.slam.optimizar()
        nodo = ctx.grafo.nodos[ctx.nodo_actual]
        odo = await ctx.robot.leer_pose()
        pose = ctx.localizador.a_mapa(odo)
        ctx.localizador.fijar(odo, Pose(nodo.x, nodo.y, pose.theta))
        if correccion >= 1.0:
            ctx.log(f"Cierre de bucle: nodos corregidos hasta {correccion:.1f} cm (residuo medio {residuo:.1f} cm).", "mapa")

    def _siguiente_frontera(self):
        """La frontera más barata: camino por el grafo hasta el nodo desde el que se vio, más el tramo recto."""
        grafo = self.ctx.grafo
        candidatas = []
        for id_marca, estimaciones in self.pendientes.items():
            if id_marca in self.fallidas or grafo.nodo_de_marca(id_marca):
                continue
            mx, my, mt = _media(estimaciones)
            px, py = punto_ante_marca(mx, my, mt, config.DISTANCIA_ANTE_MARCA_CM)
            observador = min(estimaciones, key=lambda e: e[4])[3]
            _, coste = grafo.dijkstra(self.ctx.nodo_actual, observador)
            nodo = grafo.nodos[observador]
            candidatas.append((coste + distancia(nodo.x, nodo.y, px, py), id_marca, observador, px, py, mx, my))
        return min(candidatas) if candidatas else None

    async def _visitar(self, id_marca, observador, px, py, mx, my):
        """Va a la frontera (pasando por el nodo desde el que se vio) y crea su nodo. True si lo consigue."""
        ctx, grafo = self.ctx, self.ctx.grafo
        if observador != ctx.nodo_actual and not await ir_a_nodo(ctx, observador):
            self.fallidas.add(id_marca)
            return False
        resultado = await ir_a_punto(ctx, px, py)
        if resultado != piloto.OK:
            ctx.log(f"No llego a la marca {id_marca} ({resultado}): la descarto por ahora.", "aviso")
            self.fallidas.add(id_marca)
            await ir_a_nodo(ctx, ctx.nodo_actual, relocalizar_al_llegar=False)
            return False
        await piloto.mirar_a(ctx.robot, ctx.localizador, mx, my)
        marca = await ver_marca(ctx, id_marca)
        if marca is None:
            ctx.log(f"Al llegar no veo la marca {id_marca}: la descarto.", "aviso")
            self.fallidas.add(id_marca)
            return False
        pose = await ctx.pose()
        mx, my, mt = marca_en_mapa(pose, marca, config.CAMARA_A_CENTRO_CM)
        nombre = f"E{id_marca}"
        anterior = grafo.nodos[ctx.nodo_actual]
        grafo.anadir_nodo(Nodo(nombre, pose.x, pose.y, pose.theta, id_marca, mx, my, mt, ctx.gemelo.sala_de(pose.x, pose.y)))
        ctx.slam.offsets_marca[nombre] = (mx - pose.x, my - pose.y)
        ctx.slam.anadir_odometria(anterior.nombre, nombre, pose.x - anterior.x, pose.y - anterior.y)
        grafo.anadir_arista(anterior.nombre, nombre)
        ctx.nodo_actual = nombre
        ctx.log(f"Nodo {nombre} creado en ({pose.x:.0f}, {pose.y:.0f}) cm, {grafo.nodos[nombre].sala or 'fuera de las salas'}.", "mapa")
        return True

    async def ejecutar(self):
        ctx = self.ctx
        await ctx.robot.luz("mapeo")
        await self._crear_base()
        ctx.log("Empieza el mapeo del museo.", "mapa")
        nuevo_nodo = True
        while len(ctx.grafo.nodos) < config.MAX_NODOS:
            if nuevo_nodo:
                self.cierres = 0
                rumbos = self._procesar_vistas(await barrido(ctx))
                await self._corregir_rumbo(rumbos)
                if self.cierres:
                    await self._optimizar()
                await ctx.actualizar_gemelo("mapeando")
            frontera = self._siguiente_frontera()
            if frontera is None:
                break
            nuevo_nodo = await self._visitar(*frontera[1:])
        await self._optimizar()
        for objeto in self.referencia.confirmados(config.CONFIRMACIONES_OBJETO):
            obra = ctx.gemelo.nueva_obra(objeto.clase, objeto.x, objeto.y, ancho=objeto.ancho, alto=objeto.alto)
            medida = mensajes.tamano(obra.ancho, obra.alto)
            ctx.log(f"Obra de referencia: {obra.nombre}{' (' + medida + ')' if medida else ''} en "
                    f"{obra.sala or 'sin sala'} ({obra.x:.0f}, {obra.y:.0f}) cm.", "ok")
        ctx.log(f"Mapa terminado: {len(ctx.grafo.nodos)} nodos, {len(ctx.grafo.aristas)} aristas y "
                f"{len(ctx.gemelo.obras)} obras.")
        await ir_a_nodo(ctx, "BASE")
        await ctx.actualizar_gemelo("mapa terminado", copia_de_ronda=True)
