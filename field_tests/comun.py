"""Utilidades comunes de las pruebas de field_tests."""
import asyncio
import math
import os
import sys

import config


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
