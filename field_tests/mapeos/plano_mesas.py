"""Plano del circuito con mesas (24/11/2026), limpio, a partir de field_tests.mapa_choques con las dos vueltas:

    python -m field_tests.mapa_choques datos/recorridos/bordes_20261124_172958.json datos/recorridos/bordes_20261124_173700.json

Giros corregidos: +2,2° la primera vuelta y -22,2° la segunda (empezó con el rumbo desviado). Paredes enderezadas a
horizontal o vertical (son mesas y cajas puestas según las baldosas) y sin los trozos de menos de 20 cm de las
esquinas. Las marcadas «deducida» no las tocó el robot: la tercera vuelta, que iba a medirlas, no guardó datos.

    python -m field_tests.mapeos.plano_mesas            dibuja el plano
    python -m field_tests.mapeos.plano_mesas --guardar  además lo escribe en museo.json
"""
import json
import sys
from pathlib import Path

import config
from field_tests.plano_circuito import dibujar

PAREDES = [
    ([-36, -146, -36, 156], "izquierda, con la base metida entre dos mesas hacia y = 0"),
    ([-36, 156, 373, 156], "arriba"),
    ([373, 156, 373, -12], "derecha"),
    ([373, -12, 252, -12], "abajo de Da Vinci"),
    ([252, -12, 252, 88], "pared central de Da Vinci, cara este"),
    ([252, 88, 241, 88], "extremo de la pared central"),
    ([241, 88, 241, -10], "pared central de Da Vinci, cara oeste"),
    ([241, -10, 154, -10], "abajo de la sala principal"),
    ([154, -10, 154, -64], "deducida: une la pared de abajo con la de los dinosaurios (medida solo de -25 a -10)"),
    ([154, -64, 154, -146], "derecha de los dinosaurios"),
    ([154, -146, -36, -146], "abajo de los dinosaurios"),
    ([154, -64, 23, -64], "pared de cajas de los dinosaurios, cara sur"),
    ([23, -64, 23, -56], "extremo de la pared de cajas"),
    ([23, -56, 154, -56], "pared de cajas, cara norte (medida de 35 a 80, el resto deducida)"),
]
SALAS = [
    {"nombre": "Sala de Da Vinci", "x0": 252, "y0": -12, "x1": 373, "y1": 88},
    {"nombre": "Sala de los dinosaurios", "x0": -36, "y0": -146, "x1": 154, "y1": -64},
    {"nombre": "Sala principal", "x0": -36, "y0": -56, "x1": 373, "y1": 156},
]


def museo_nuevo(anterior):
    m = dict(anterior)
    m["nombre"] = "Museo de demostración (circuito del pruebas con mesas)"
    m["nota"] = ("Circuito con mesas y cajas (24/11/2026). Plano medido por choques con P15 (dos vueltas juntas, "
                 "315 choques), enderezado. Origen: el robot tras salir de la base (30 cm marcha atrás y media "
                 "vuelta), mirando a la sala (+x); +y hacia la pared de arriba. En cm.")
    m["salas"] = SALAS
    m["paredes"] = [p for p, _ in PAREDES]
    m["paredes_nota"] = [n for _, n in PAREDES]
    m["base"] = [-36, 0]
    m["obstaculos"] = []
    m["puntos_medidos"] = {
        "inicio": {"x": 0, "y": 0, "theta": 0, "estado": "El robot tras salir de la base, mirando a la sala."},
        "Sala de los dinosaurios": {"x": 59, "y": -105, "theta": 0, "estado": "Centro según el plano (sin probar)."},
        "Sala de Da Vinci": {"x": 312, "y": 38, "theta": -90, "estado": "Centro según el plano (sin probar)."},
    }
    m["estado_del_plano"] = ("MEDIDO por choques (24/11/2026), error de unos 5 cm. Deducidas: la unión x = 154 entre "
                             "y = -64 y -25 y parte de la cara norte de la pared de cajas. Salas puestas por la forma, "
                             "sin confirmar.")
    m.pop("ruta_prueba", None)
    return m


def main():
    anterior = json.loads(config.FICHERO_MUSEO.read_text(encoding="utf-8"))
    m = museo_nuevo(anterior)
    carpeta = Path(__file__).parent
    dibujar(m, carpeta / "plano_mesas_2026-11-24.png", titulo="Plano del circuito con mesas (24/11)")
    print(f"Dibujo: {carpeta / 'plano_mesas_2026-11-24.png'}")
    if "--guardar" in sys.argv:
        copia = config.DATOS / "recorridos" / "museo_antes_plano_mesas.json"
        copia.write_text(json.dumps(anterior, ensure_ascii=False, indent=2), encoding="utf-8")
        config.FICHERO_MUSEO.write_text(json.dumps(m, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"museo.json actualizado (copia del anterior en {copia}).")


if __name__ == "__main__":
    main()
