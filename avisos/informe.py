"""Informe visual de cada ronda: una página HTML autocontenida (con las imágenes incrustadas).

Se guarda en datos/informes/ronda_NN.html, se envía por Telegram al terminar la ronda y se abre desde el visor.
Sirve también como evidencia para el informe final del proyecto.
"""
import base64
import html
import time
from pathlib import Path

from avisos.mensajes import ubicacion
from avisos.plano import dibujar_plano

TIPOS = {"nuevo": ("Objeto nuevo", "rojo"), "desaparecido": ("Obra que falta", "ambar"), "intruso": ("Intruso", "morado")}
ESTADOS = {"pendiente": ("Pendiente", "rojo"), "normal": ("Es normal", "verde"), "atendida": ("Atendida", "verde")}

ESTILO = """
:root { --fondo:#f8fafc; --tarjeta:#fff; --texto:#0f172a; --suave:#64748b; --borde:#e2e8f0; --azul:#1e3a8a;
        --rojo:#dc2626; --ambar:#d97706; --verde:#16a34a; --morado:#7c3aed; }
* { box-sizing:border-box; }
body { margin:0; background:var(--fondo); color:var(--texto); font:15px/1.45 "Segoe UI",system-ui,sans-serif; }
.cabecera { background:linear-gradient(120deg,#0f172a,#1e3a8a); color:#fff; padding:28px 32px; }
.cabecera h1 { margin:0 0 4px; font-size:26px; } .cabecera p { margin:0; color:#cbd5e1; }
main { max-width:1100px; margin:0 auto; padding:24px 20px 40px; }
.kpis { display:grid; grid-template-columns:repeat(auto-fit,minmax(150px,1fr)); gap:12px; margin-bottom:22px; }
.kpi { background:var(--tarjeta); border:1px solid var(--borde); border-radius:12px; padding:14px 16px; }
.kpi b { display:block; font-size:28px; } .kpi span { color:var(--suave); font-size:13px; }
.kpi.rojo b { color:var(--rojo); } .kpi.ambar b { color:var(--ambar); } .kpi.morado b { color:var(--morado); }
h2 { font-size:18px; margin:26px 0 10px; color:var(--azul); }
.panel { background:var(--tarjeta); border:1px solid var(--borde); border-radius:12px; padding:14px; }
.panel img { width:100%; border-radius:8px; display:block; }
.alertas { display:grid; grid-template-columns:repeat(auto-fit,minmax(320px,1fr)); gap:14px; }
.alerta { background:var(--tarjeta); border:1px solid var(--borde); border-radius:12px; overflow:hidden; }
.alerta img { width:100%; display:block; } .alerta .cuerpo { padding:12px 14px; }
.alerta h3 { margin:0 0 6px; font-size:16px; } .alerta p { margin:3px 0; color:var(--suave); font-size:14px; }
.pastilla { display:inline-block; padding:2px 9px; border-radius:999px; font-size:12px; font-weight:600; color:#fff; margin-right:6px; }
.pastilla.rojo { background:var(--rojo); } .pastilla.ambar { background:var(--ambar); }
.pastilla.verde { background:var(--verde); } .pastilla.morado { background:var(--morado); }
.vacio { color:var(--suave); font-style:italic; }
.eventos { list-style:none; padding:0; margin:0; } .eventos li { padding:6px 0; border-bottom:1px solid var(--borde); font-size:14px; }
.eventos time { color:var(--suave); display:inline-block; width:74px; font-variant-numeric:tabular-nums; }
footer { color:var(--suave); font-size:12px; text-align:center; margin-top:30px; }
"""


def _img(datos, tipo="image/png"):
    return f"data:{tipo};base64,{base64.b64encode(datos).decode()}" if datos else ""


def _leer(carpeta, ruta):
    if not ruta:
        return None
    fichero = Path(carpeta) / ruta
    return fichero.read_bytes() if fichero.exists() else None


def _tarjeta_alerta(gemelo, anomalia, carpeta):
    tipo, color = TIPOS.get(anomalia.tipo, (anomalia.tipo, "rojo"))
    estado, color_estado = ESTADOS.get(anomalia.estado, (anomalia.estado, "rojo"))
    lugar, _, coordenadas = anomalia.descripcion.rpartition(" (")
    if not lugar:
        lugar, coordenadas = ubicacion(gemelo, anomalia.x, anomalia.y)
    coordenadas = coordenadas.rstrip(")")
    foto = _leer(carpeta, anomalia.foto)
    imagen = f'<img src="{_img(foto, "image/jpeg")}" alt="Foto de {anomalia.id}">' if foto else ""
    decidido = f" por {html.escape(anomalia.decidido_por)}" if anomalia.decidido_por else ""
    return f"""<article class="alerta">{imagen}<div class="cuerpo">
<h3>{anomalia.id} · {html.escape(anomalia.que or anomalia.clase)}</h3>
<p><span class="pastilla {color}">{tipo}</span><span class="pastilla {color_estado}">{estado}{decidido}</span></p>
<p>📍 {html.escape(lugar)}</p><p>🧭 {coordenadas}</p></div></article>"""


def generar_informe(gemelo, resumen, carpeta_datos):
    """Escribe el informe de la ronda y devuelve (ruta, bytes del HTML)."""
    ronda = resumen["ronda"]
    anomalias = [a for a in gemelo.anomalias if a.ronda == ronda]
    plano = dibujar_plano(gemelo, titulo=f"Ronda {ronda}", subtitulo="Recorrido del robot y alertas numeradas",
                          ronda_recorrido=ronda, numerar_anomalias=anomalias)
    minutos, segundos = divmod(int(resumen.get("duracion_s", 0)), 60)
    pendientes = sum(a.estado == "pendiente" for a in gemelo.anomalias)
    kpis = [("Nodos visitados", resumen["nodos"], ""), ("Duración", f"{minutos}:{segundos:02d}", ""),
            ("Objetos nuevos", resumen["nuevos"], "rojo"), ("Obras que faltan", resumen["desaparecidos"], "ambar"),
            ("Intrusos", resumen["intrusos"], "morado"), ("Alertas pendientes", pendientes, "rojo" if pendientes else "")]
    correccion = resumen.get("correccion_media_cm")
    if correccion is not None:
        kpis.append(("Corrección media al relocalizar", f"{correccion:.0f} cm", ""))
    tarjetas = "".join(_tarjeta_alerta(gemelo, a, carpeta_datos) for a in anomalias)
    eventos = "".join(f'<li><time>{e["instante"]:.0f} s</time>{html.escape(e["texto"])}</li>'
                      for e in gemelo.eventos if e.get("ronda") == ronda)
    fecha = time.strftime("%d/%m/%Y a las %H:%M", time.localtime(resumen.get("inicio")))
    pagina = f"""<!doctype html><html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>Ronda {ronda} · {html.escape(gemelo.nombre)}</title>
<style>{ESTILO}</style></head><body>
<header class="cabecera"><h1>Informe de la ronda {ronda}</h1><p>{html.escape(gemelo.nombre)} · {fecha}</p></header>
<main>
<section class="kpis">{''.join(f'<div class="kpi {c}"><b>{v}</b><span>{t}</span></div>' for t, v, c in kpis)}</section>
<h2>Plano de la ronda</h2><div class="panel"><img src="{_img(plano)}" alt="Plano de la ronda"></div>
<h2>Alertas</h2>{f'<div class="alertas">{tarjetas}</div>' if tarjetas else '<p class="vacio">Sin alertas en esta ronda: todo en su sitio.</p>'}
<h2>Registro</h2><div class="panel"><ul class="eventos">{eventos}</ul></div>
<footer>Robot vigilante de museo · Equipo 05 · Robots Autónomos (UIE)</footer>
</main></body></html>"""
    carpeta = Path(carpeta_datos) / "informes"
    carpeta.mkdir(parents=True, exist_ok=True)
    ruta = carpeta / f"ronda_{ronda:02d}.html"
    datos = pagina.encode("utf-8")
    ruta.write_bytes(datos)
    return ruta, datos
