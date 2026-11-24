"""Utilidades comunes de las pruebas de field_tests."""
import asyncio
import math
import os
import sys

import config


def modo_sin_portatil():
    """Para pruebas con el robot solo (el portátil en la mesa, por Bluetooth): más rápido y con menos margen.

    Los márgenes grandes de config.py son por las esquinas del portátil; sin él, el robot solo mide 34 cm.
    """
    config.VELOCIDAD_RONDA_CM_S = 15.0
    config.VELOCIDAD_GIRO_SUAVE_GRADOS_S = 45.0
    config.ACELERACION_MAX_CM_S2 = 25.0
    config.ACELERACION_GIRO_MAX_GRADOS_S2 = 120.0
    config.DECELERACION_MAX_CM_S2 = 150.0
    config.DECELERACION_GIRO_MAX_GRADOS_S2 = 300.0
    config.D_PARADA_CM = 15.0
    config.D_FRENADA_CM = 30.0
    config.GIRO_EXTRA_RODEO_GRADOS = 10.0
    config.PASO_RODEO_CM = 35.0
    print("Modo sin portátil: 15 cm/s, frenada casi inmediata, parada a 15 cm y frenada a 30 cm.")


def preparar_consola():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")


def con_robot(prueba):
    """Conecta con el Create 3 por Bluetooth y ejecuta `async def prueba(robot)` con robot.create3.RobotCreate3."""
    from irobot_edu_sdk.robots import event

    from robot.create3 import RobotCreate3, conectar

    preparar_consola()
    sdk = conectar()
    robot = RobotCreate3(sdk)

    @event(sdk.when_play)
    async def al_conectar(_robot):
        try:
            await prueba(robot)
        except Exception as error:
            print(f"\nError en la prueba: {error!r}")
        finally:
            await robot.parar()
            print("\nPrueba terminada: me desconecto del robot.")
            try:
                await sdk.disconnect()
                await asyncio.sleep(1.0)
            except Exception:
                pass
            os._exit(0)

    print(f"Conectando con {config.NOMBRE_ROBOT}...")
    sdk.play()


def cm(valor):
    return "libre" if math.isinf(valor) else f"{valor:5.1f}"
