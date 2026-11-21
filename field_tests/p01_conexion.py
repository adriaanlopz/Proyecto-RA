"""P01 · Conexión: batería, odometría, luces, sonido e IR. Si esto funciona, el adaptador del Create 3 está bien.

    python -m field_tests.p01_conexion
"""
from field_tests.comun import cm, con_robot


async def prueba(robot):
    print(f"Batería: {await robot.bateria()} %")
    pose = await robot.leer_pose()
    print(f"Odometría: x = {pose.x:.1f} cm, y = {pose.y:.1f} cm, rumbo = {pose.theta:.1f}°")
    for estado in ("mapeo", "ronda", "aviso", "alarma", "persecucion", "ok"):
        print(f"Luz: {estado}")
        await robot.luz(estado)
        await robot.esperar(0.7)
    for tipo in ("ok", "aviso", "alarma"):
        print(f"Sonido: {tipo}")
        await robot.sonido(tipo)
    ir = await robot.leer_ir()
    print("IR (cm, de derecha a izquierda):", "  ".join(cm(d) for d in ir))


if __name__ == "__main__":
    con_robot(prueba)
