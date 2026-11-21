"""Dónde está un objeto: posición en el mapa a partir de lo que ve la cámara, y descripción para el aviso."""
from nucleo.geometria import distancia, punto_visto_en_mapa


def posicion_objeto(pose_robot, objeto, camara_a_centro):
    """Posición (x, y) en el mapa de un objeto visto, o None si no se conoce su distancia."""
    if objeto.distancia is None:
        return None
    return punto_visto_en_mapa(pose_robot, objeto.distancia, objeto.rumbo, camara_a_centro)


def _metros(cm):
    return f"{cm / 100:.1f}".replace(".", ",")


def describir_ubicacion(gemelo, x, y, excluir_obra=None):
    """Texto con la sala, la obra más cercana y las coordenadas: «Sala 2, a 0,8 m de Jarrón 1 (x = 2,4 m, y = 1,1 m)»."""
    partes = []
    sala = gemelo.sala_de(x, y)
    if sala:
        partes.append(sala)
    obra = gemelo.obra_mas_cercana(x, y, excluir=excluir_obra)
    if obra:
        partes.append(f"a {_metros(distancia(obra.x, obra.y, x, y))} m de «{obra.nombre}»")
    texto = ", ".join(partes) if partes else "Ubicación"
    return f"{texto} (x = {_metros(x)} m, y = {_metros(y)} m)"
