"""Escritura por consola que no falla si la terminal de Windows no admite emojis."""
import sys


def escribir(texto):
    try:
        print(texto)
    except UnicodeEncodeError:
        codificacion = sys.stdout.encoding or "ascii"
        print(texto.encode(codificacion, "replace").decode(codificacion))
