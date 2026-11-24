"""Saca el plano de una vuelta de P15 en modo choque: cada choque es un punto de pared.

En cada choque el robot toca la pared con el parachoques delantero derecho (va curvando hacia ella): la pared está a
radio + 1 cm del centro, en la dirección perpendicular a la pared más cercana a theta - 65°. Antes se endereza la
odometría: se gira todo para que los tramos rectos del camino queden horizontales o verticales.

    python -m field_tests.mapa_choques datos/recorridos/bordes_20261124_172958.json
    python -m field_tests.mapa_choques datos/recorridos/bordes_20261124_172958.json --guardar
"""
import argparse
import json
import math
import statistics
import time
from pathlib import Path

import config
from field_tests.mapa_bordes import a_paredes, ajustar, cerrar_esquinas, juntar
from field_tests.mapa_bordes import tramos as dividir
import field_tests.mapa_bordes as mb
from field_tests.plano_circuito import dibujar

ANGULO_CONTACTO = -65.0


def giro_odometria(muestras):
    """Ángulo (grados) que hay que restar para que los tramos rectos queden alineados con los ejes."""
    desvios = []
    pasos = [(m[1], m[2]) for m in muestras if m[4] == "pared"]
    for a, b in zip(pasos[::20], pasos[20::20]):
        if math.dist(a, b) >= 15.0:
            ang = math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))
            desvios.append((ang + 45.0) % 90.0 - 45.0)
    return statistics.median(desvios) if desvios else 0.0


def enderezar(vueltas):
    """Endereza cada vuelta por separado: la primera gira sobre la salida (0, 0) y cada continuación sobre su primer
    punto, que es donde acabó la anterior. Devuelve (muestras, choques, giros) en el plano enderezado."""
    muestras, choques, giros = [], [], []
    anterior = lambda x, y: (x, y)  # noqa: E731
    for v in vueltas:
        giro = giro_odometria(v["muestras"])
        pivote = (0.0, 0.0) if not muestras else tuple(v["muestras"][0][1:3])
        base = anterior(*pivote)

        def transformar(x, y, giro=giro, pivote=pivote, base=base):
            dx, dy = girar(x - pivote[0], y - pivote[1], -giro)
            return base[0] + dx, base[1] + dy

        for m in v["muestras"]:
            x, y = transformar(m[1], m[2])
            muestras.append([m[0], x, y, m[3] - giro] + m[4:])
        for c in v["choques"]:
            x, y = transformar(c[0], c[1])
            choques.append([x, y, c[2] - giro])
        giros.append(giro)
        anterior = transformar
    return muestras, choques, giros


def girar(x, y, grados):
    r = math.radians(grados)
    return x * math.cos(r) - y * math.sin(r), x * math.sin(r) + y * math.cos(r)


def contactos(choques, correccion):
    """[(x, y, normal)] de cada choque, con la normal (0, 90, 180, 270) hacia la pared."""
    salida = []
    for x, y, theta in choques:
        x, y = girar(x, y, -correccion)
        r = math.radians(theta - correccion + ANGULO_CONTACTO)
        d = config.RADIO_ROBOT_CM + 1.0
        salida.append((x + d * math.cos(r), y + d * math.sin(r), None))
    return salida


def tramos(puntos):
    """Rectas de los choques: se cortan donde hay un salto de más de 40 cm, cada trozo se divide en tramos rectos
    (Douglas-Peucker) y cada tramo se ajusta a una recta, enderezada solo si está a menos de 15° de un eje."""
    grupos, actual = [], []
    for x, y, _ in puntos:
        if actual and math.dist(actual[-1], (x, y)) > 40.0:
            grupos.append(actual)
            actual = []
        actual.append((x, y))
    grupos.append(actual)
    rectas = []
    for grupo in grupos:
        if len(grupo) >= 3:
            rectas += [ajustar(t) for t in dividir(grupo) if len(t) >= 3 and math.dist(t[0], t[-1]) >= 8.0]
    return rectas


def main():
    p = argparse.ArgumentParser()
    p.add_argument("datos", nargs="+", help="una o varias vueltas en el mismo origen (se juntan)")
    p.add_argument("--guardar", action="store_true", help="sustituye las paredes de museo.json (con copia)")
    args = p.parse_args()
    vueltas = [json.loads(Path(f).read_text(encoding="utf-8")) for f in args.datos]
    muestras, choques, giros = enderezar(vueltas)
    correccion = 0.0
    datos = {"fecha": " + ".join(v["fecha"] for v in vueltas), "muestras": muestras, "choques": choques}
    print("Giro corregido en cada vuelta: " + ", ".join(f"{g:+.1f}°" for g in giros))
    mb.ENDEREZAR_GRADOS = 45.0
    puntos = contactos(choques, 0.0)
    rectas = cerrar_esquinas(juntar(tramos(puntos)))
    paredes = a_paredes(rectas, minimo=10.0)
    camino = [(m[1], m[2]) for m in muestras]
    museo = {"nombre": "Circuito nuevo", "paredes": paredes, "salas": []}
    salida = Path(args.datos[0]).with_name(Path(args.datos[0]).stem + ("_juntas" if len(args.datos) > 1 else "") + "_plano.png")
    dibujar(museo, salida, camino=camino, puntos=[(x, y) for x, y, _ in puntos],
            titulo="Plano por choques · circuito con mesas (24/11)")
    print(f"Giro de la odometría corregido: {correccion:+.1f}° · {len(puntos)} choques · {len(paredes)} paredes")
    print(f"Dibujo: {salida}")
    for s in paredes:
        print("  ", s)
    if args.guardar:
        anterior = config.FICHERO_MUSEO.read_text(encoding="utf-8")
        copia = config.DATOS / "recorridos" / f"museo_anterior_{time.strftime('%Y%m%d_%H%M%S')}.json"
        copia.write_text(anterior, encoding="utf-8")
        m = json.loads(anterior)
        m["paredes"] = paredes
        m["salas"], m["obstaculos"], m["puntos_medidos"] = [], [], {"inicio": m.get("puntos_medidos", {}).get("inicio")}
        m["nota"] = (f"Circuito nuevo con mesas (24/11/2026). Plano sacado de los choques de P15 ({datos['fecha']}, "
                     f"{len(puntos)} choques), con la odometría girada {correccion:+.1f}°. Origen: el robot tras salir "
                     "de la base (30 cm marcha atrás y media vuelta), mirando a la sala (+x).")
        m["estado_del_plano"] = "MEDIDO por choques. Salas sin poner todavía."
        config.FICHERO_MUSEO.write_text(json.dumps(m, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"museo.json actualizado (copia del anterior en {copia}).")


if __name__ == "__main__":
    main()
