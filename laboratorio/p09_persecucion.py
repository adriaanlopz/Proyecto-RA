"""P09 · Persecución aislada: el robot espera quieto a que pase alguien y aplica el protocolo de persecución.

Que un compañero cruce despacio por delante a unos 2 m. El robot debe confirmar, seguirle a 1 m sin acercarse a
menos de 70 cm, avisar (por Telegram si está configurado) y parar a los 30 s o si le pierde. Deja espacio libre.

    python -m laboratorio.p09_persecucion
"""
import config
from avisos.notificador import crear_notificador
from gemelo.gemelo import Gemelo
from laboratorio.comun import con_robot
from mision.contexto import Contexto
from nucleo.tipos import Pose
from persecucion.perseguir import perseguir
from vision.percepcion import PercepcionCamara


async def prueba(robot):
    carpeta = config.DATOS / "pruebas"
    percepcion = PercepcionCamara()
    gemelo = Gemelo.desde_museo(config.FICHERO_MUSEO)
    gemelo.salas = []
    ctx = Contexto(robot, percepcion, gemelo, None, crear_notificador(carpeta), carpeta)
    ctx.localizador.fijar(await robot.leer_pose(), Pose(0.0, 0.0, 0.0))
    try:
        print("Esperando a que aparezca alguien (60 s)...")
        inicio = robot.ahora()
        while robot.ahora() - inicio < 60:
            observacion = await percepcion.observar(quieto=True)
            if observacion.intrusos(config.CLASES_INTRUSO):
                motivo = await perseguir(ctx)
                print(f"Persecución terminada: {motivo}")
                return
            await robot.esperar(0.2)
        print("No ha aparecido nadie.")
    finally:
        percepcion.cerrar()


if __name__ == "__main__":
    con_robot(prueba)
