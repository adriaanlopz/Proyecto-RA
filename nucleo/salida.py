"""Escritura por consola con colores por tipo de mensaje, que no falla si la terminal no admite emojis."""
import os
import sys

COLORES = {
    "info": "",
    "mapa": "\033[94m",
    "ok": "\033[92m",
    "aviso": "\033[93m",
    "alerta": "\033[1;91m",
    "persecucion": "\033[95m",
    "tenue": "\033[90m",
}
FIN = "\033[0m"
_activado = False


def _colores_disponibles():
    global _activado
    if not sys.stdout.isatty():
        return False
    if not _activado and os.name == "nt":
        os.system("")
        _activado = True
    return True


def escribir(texto, tipo="info"):
    color = COLORES.get(tipo, "") if _colores_disponibles() else ""
    linea = f"{color}{texto}{FIN}" if color else texto
    try:
        print(linea)
    except UnicodeEncodeError:
        codificacion = sys.stdout.encoding or "ascii"
        print(linea.encode(codificacion, "replace").decode(codificacion))


def registro(instante, texto, tipo="info"):
    """Línea del registro de la misión: «[  12.3 s] texto», con el tiempo en gris."""
    if _colores_disponibles():
        escribir(f"{COLORES['tenue']}[{instante:7.1f} s]{FIN} {COLORES.get(tipo, '')}{texto}{FIN}")
    else:
        escribir(f"[{instante:7.1f} s] {texto}")
