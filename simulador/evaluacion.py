"""Métricas de la simulación: error del mapa y de las obras frente a la verdad del mundo simulado."""
from nucleo.geometria import distancia


def error_del_mapa(gemelo, mundo):
    """Error (cm) de la posición estimada de cada marca y de cada obra, frente a la real."""
    reales = {m.id: m for m in mundo.marcas}
    marcas = {}
    for nodo in gemelo.grafo.nodos.values():
        if nodo.marca is not None and nodo.marca in reales and nodo.marca_x is not None:
            real = reales[nodo.marca]
            marcas[nodo.nombre] = distancia(nodo.marca_x, nodo.marca_y, real.x, real.y)
    obras = {}
    for obra in gemelo.obras:
        candidatos = [o for o in mundo.objetos if o.clase == obra.clase]
        if candidatos:
            obras[obra.nombre] = min(distancia(obra.x, obra.y, o.x, o.y) for o in candidatos)
    return {"marcas": marcas, "obras": obras,
            "marca_media": sum(marcas.values()) / len(marcas) if marcas else None,
            "marca_maxima": max(marcas.values()) if marcas else None,
            "marcas_encontradas": len(marcas), "marcas_totales": len(reales)}
