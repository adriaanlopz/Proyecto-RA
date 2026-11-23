"""Textos de los avisos en HTML de Telegram (negritas e iconos), con versión en texto plano para la consola."""
import html
import re
import time

from nucleo.geometria import distancia

TITULOS = {
    "nuevo": ("🚨", "OBJETO NUEVO"),
    "desaparecido": ("🖼️", "FALTA UNA OBRA"),
    "intruso": ("🚷", "INTRUSO"),
}


def e(texto):
    return html.escape(str(texto), quote=False)


def metros(cm):
    return f"{cm / 100:.1f}".replace(".", ",")


def tamano(ancho=None, alto=None):
    """«32 × 45 cm», «32 cm de ancho» o «» si no se ha podido medir."""
    if ancho and alto:
        return f"{ancho:.0f} × {alto:.0f} cm"
    if ancho:
        return f"{ancho:.0f} cm de ancho"
    return ""


def describir(clase, ancho=None, alto=None, en_movimiento=False):
    """Qué es, en palabras: «persona», «algo que se mueve» u «objeto de unos 32 × 45 cm»."""
    if clase == "persona":
        return "persona"
    if clase == "movimiento":
        return "algo que se mueve"
    nombre = "objeto" if clase == "objeto" else clase
    if en_movimiento:
        nombre += " en movimiento"
    medida = tamano(ancho, alto)
    return f"{nombre} de unos {medida}" if medida else nombre


def lugar_en_camara(distancia_cm, rumbo):
    """«a 1,4 m, 12° a la izquierda» desde la cámara."""
    lado = "de frente" if abs(rumbo) < 5 else f"{abs(rumbo):.0f}° a la {'izquierda' if rumbo > 0 else 'derecha'}"
    return f"a {metros(distancia_cm)} m, {lado}"


def ubicacion(gemelo, x, y, excluir_obra=None):
    """(lugar, coordenadas): («Sala 2, a 1,8 m de «Silla 4»», «x = 5,0 m · y = 1,7 m»)."""
    partes = []
    sala = gemelo.sala_de(x, y)
    if sala:
        partes.append(sala)
    obra = gemelo.obra_mas_cercana(x, y, excluir=excluir_obra)
    if obra:
        partes.append(f"a {metros(distancia(obra.x, obra.y, x, y))} m de «{obra.nombre}»")
    return ", ".join(partes) or "Fuera de las salas", f"x = {metros(x)} m · y = {metros(y)} m"


def alerta(anomalia, que, lugar, coordenadas, extra=None, instante=None):
    icono, titulo = TITULOS.get(anomalia.tipo, ("⚠️", anomalia.tipo.upper()))
    hora = time.strftime("%d/%m %H:%M", time.localtime(instante))
    lineas = [f"{icono} <b>{titulo} · {e(que)}</b>", f"📍 {e(lugar)}", f"🧭 {coordenadas}"]
    if extra:
        lineas.append(e(extra))
    lineas.append(f"🕒 {hora} · Ronda {anomalia.ronda} · {anomalia.id}")
    return "\n".join(lineas)


def posicion_intruso(lugar, coordenadas):
    return f"📍 <b>Intruso</b> en {e(lugar)} ({coordenadas})"


def fin_persecucion(motivo, lugar=None, coordenadas=None, sala=None, recorrido_cm=None):
    lineas = [f"🏁 <b>Fin de la persecución</b>: {e(motivo)}."]
    if lugar:
        lineas.append(f"📍 Última posición: {e(lugar)} ({coordenadas})")
    if sala:
        lineas.append(f"➡️ Huye hacia {e(sala)}")
    if recorrido_cm:
        lineas.append(f"📏 Recorrido del intruso: {metros(recorrido_cm)} m")
    return "\n".join(lineas)


def cuantos(n, singular, plural):
    return f"{n} {singular if n == 1 else plural}"


def resumen_ronda(r):
    minutos, segundos = divmod(int(r.get("duracion_s", 0)), 60)
    return "\n".join([
        f"✅ <b>Ronda {r['ronda']} terminada</b>",
        f"🗺️ {cuantos(r['nodos'], 'nodo visitado', 'nodos visitados')} · ⏱️ {minutos} min {segundos:02d} s",
        f"🆕 {cuantos(r['nuevos'], 'objeto nuevo', 'objetos nuevos')} · "
        f"🖼️ {cuantos(r['desaparecidos'], 'obra que falta', 'obras que faltan')} · "
        f"🚷 {cuantos(r['intrusos'], 'intruso', 'intrusos')}",
    ])


def plano(texto_html):
    """Versión en texto plano (para la consola y el registro)."""
    return html.unescape(re.sub(r"<[^>]+>", "", texto_html))
