"""Vigilante de museo: programa principal.

Ejemplos:
    python main.py --simulado                 Demo completa sin robot: mapeo y 2 rondas en el museo simulado
    python main.py --simulado --visor         Lo mismo, con el gemelo 3D en http://localhost:8000
    python main.py                            Con el Create 3: mapeo y 1 ronda
    python main.py --solo-rondas --rondas 3   Con el Create 3 y el mapa ya guardado: 3 rondas
    python main.py --simulado --tiempo-real --velocidad 3 --visor
                                              Simulación a velocidad real (x3) con el bot de Telegram
    python main.py --servicio                 Con el Create 3: al terminar, espera en la base a /ronda
"""
import argparse
import asyncio
import sys

import config


def argumentos():
    p = argparse.ArgumentParser(description="Robot vigilante de museo (Create 3)")
    p.add_argument("--simulado", action="store_true", help="usa el museo simulado en lugar del robot")
    p.add_argument("--rondas", type=int, default=None, help="número de rondas (2 en simulación, 1 con el robot)")
    p.add_argument("--solo-rondas", action="store_true", help="no mapea: usa el gemelo guardado en datos/")
    p.add_argument("--visor", action="store_true", help="sirve el gemelo 3D en http://localhost:8000")
    p.add_argument("--camara", default=None, help="índice de la webcam o dirección de la cámara IP")
    p.add_argument("--tiempo-real", action="store_true", help="simulación al ritmo del reloj, con Telegram si hay .env")
    p.add_argument("--velocidad", type=float, default=1.0, help="multiplica la velocidad de la simulación en tiempo real")
    p.add_argument("--servicio", action="store_true", help="al terminar, espera en la base órdenes por Telegram")
    return p.parse_args()


def preparar_salida():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    config.DATOS.mkdir(exist_ok=True)


def arrancar_visor():
    from gemelo.servidor import servir_en_segundo_plano
    servir_en_segundo_plano(config.DATOS)
    print("Gemelo 3D en http://localhost:8000")


def ejecutar_simulado(args):
    from mision.mision import Mision, contexto_simulado
    from simulador.evaluacion import error_del_mapa
    automaticas = {"nuevo": "normal"}
    notificador = None
    if args.tiempo_real:
        from avisos.notificador import crear_notificador
        notificador = crear_notificador(config.DATOS, automaticas)
        print(f"Simulación en tiempo real (x{args.velocidad:g}) con avisos por "
              f"{'Telegram' if type(notificador).__name__ == 'NotificadorTelegram' else 'consola'}.")
    ctx, mundo = contexto_simulado(config.DATOS, automaticas, notificador=notificador, tiempo_real=args.tiempo_real,
                                   velocidad=args.velocidad)
    mision = Mision(ctx, rondas=2 if args.rondas is None else args.rondas, servicio=args.servicio)
    try:
        resumenes = asyncio.run(mision.ejecutar())
    except KeyboardInterrupt:
        print("\nSimulación detenida.")
        return
    print("\nResumen de las rondas:")
    for r in resumenes:
        print(f"  Ronda {r['ronda']}: {r['nodos']} nodos, {r['nuevos']} nuevos, {r['desaparecidos']} desaparecidas, "
              f"{r['intrusos']} intrusos")
    errores = error_del_mapa(ctx.gemelo, mundo)
    print(f"Marcas encontradas: {errores['marcas_encontradas']} de {errores['marcas_totales']} · "
          f"error medio {errores['marca_media']:.1f} cm · máximo {errores['marca_maxima']:.1f} cm")
    print("Error de las obras (cm):", {k: round(v, 1) for k, v in errores["obras"].items()})


def ejecutar_real(args):
    from avisos.notificador import crear_notificador
    from gemelo.gemelo import Gemelo
    from mapa.slam import SlamTopologico
    from mision.contexto import Contexto
    from mision.mision import Mision
    from robot.create3 import ConexionPerdida, RobotCreate3, conectar
    from vision.percepcion import PercepcionCamara

    gemelo = Gemelo.cargar(config.DATOS) if args.solo_rondas else Gemelo.desde_museo(config.FICHERO_MUSEO)
    if gemelo is None:
        print("No hay un gemelo guardado en datos/: primero hay que mapear (sin --solo-rondas).")
        return
    fuente = int(args.camara) if args.camara and args.camara.isdigit() else args.camara
    percepcion = PercepcionCamara(fuente)
    slam = SlamTopologico(gemelo.grafo, config.PESO_ODOMETRIA, config.PESO_CAMARA)
    sdk = conectar()
    robot = RobotCreate3(sdk)
    ctx = Contexto(robot, percepcion, gemelo, slam, crear_notificador(config.DATOS), config.DATOS)
    mision = Mision(ctx, rondas=1 if args.rondas is None else args.rondas, mapear=not args.solo_rondas,
                    servicio=args.servicio)

    from irobot_edu_sdk.robots import event

    @event(sdk.when_play)
    async def al_conectar(_robot):
        try:
            await mision.ejecutar()
        except ConexionPerdida as error:
            print(f"\n{error} La misión se detiene.")
            await ctx.notificador.enviar_texto("🔌 <b>He perdido la conexión con el robot.</b> La misión se ha detenido.")
        finally:
            try:
                await robot.parar()
            except Exception:
                pass
            percepcion.cerrar()
            print("Misión terminada. Pulse Ctrl+C para desconectar.")

    print(f"Conectando con {config.NOMBRE_ROBOT}...")
    sdk.play()


def main():
    args = argumentos()
    preparar_salida()
    if args.visor:
        arrancar_visor()
    if args.simulado:
        ejecutar_simulado(args)
    else:
        ejecutar_real(args)


if __name__ == "__main__":
    main()
