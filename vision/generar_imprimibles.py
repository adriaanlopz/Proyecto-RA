import cv2
from PIL import Image, ImageDraw, ImageFont

import vision

PPP = 300
A4_VERTICAL = (2480, 3508)
A4_HORIZONTAL = (3508, 2480)
CARPETA_SALIDA = vision.CARPETA / "imprimir"


def px(cm):
    return round(cm / 2.54 * PPP)


def fuente(tamano, negrita=False):
    for nombre in (("calibrib.ttf", "arialbd.ttf") if negrita else ("calibri.ttf", "arial.ttf")):
        try:
            return ImageFont.truetype(nombre, tamano)
        except OSError:
            continue
    return ImageFont.load_default()


def regla(dibujo, x0, y, cm=10):
    paso = px(1)
    dibujo.line([(x0, y), (x0 + paso * cm, y)], fill=0, width=4)
    for i in range(cm + 1):
        alto = 45 if i % 5 == 0 else 28
        dibujo.line([(x0 + paso * i, y), (x0 + paso * i, y - alto)], fill=0, width=4)
    dibujo.text((x0 + paso * cm / 2, y + 18), f"{cm} cm (compruébalo con una regla)", font=fuente(40), fill=0, anchor="ma")


def pagina_marca(id_marca, nombre, lado_cm):
    modulo = px(lado_cm) // 6
    lado = modulo * 6
    marca = cv2.aruco.generateImageMarker(vision.DICCIONARIO, id_marca, 6, borderBits=1)
    marca = cv2.resize(marca, (lado, lado), interpolation=cv2.INTER_NEAREST)
    pagina = Image.new("L", A4_VERTICAL, 255)
    x0 = (A4_VERTICAL[0] - lado) // 2
    y0 = px(3)
    pagina.paste(Image.fromarray(marca), (x0, y0))
    d = ImageDraw.Draw(pagina)
    cx = A4_VERTICAL[0] // 2
    y = y0 + lado + px(1.2)
    d.text((cx, y), nombre, font=fuente(260, True), fill=0, anchor="ma")
    y += 330
    d.text((cx, y), f"Marca ArUco id {id_marca} · diccionario 4x4_50", font=fuente(60), fill=0, anchor="ma")
    y += 100
    d.text((cx, y), f"Lado del cuadrado negro: {lado / PPP * 2.54:.1f} cm", font=fuente(60, True), fill=0, anchor="ma")
    y += 110
    d.text((cx, y), "Imprimir al 100 % (tamaño real), en papel mate, sin recortar el margen blanco.", font=fuente(44), fill=0, anchor="ma")
    y += 64
    d.text((cx, y), "Pegar sobre cartón rígido con el centro de la marca a la altura de la cámara.", font=fuente(44), fill=0, anchor="ma")
    regla(d, cx - px(5), y + 200)
    return pagina


def pagina_tablero(esquinas_internas, lado_cuadro_mm):
    columnas, filas = esquinas_internas[0] + 1, esquinas_internas[1] + 1
    cuadro = round(lado_cuadro_mm / 25.4 * PPP)
    pagina = Image.new("L", A4_HORIZONTAL, 255)
    d = ImageDraw.Draw(pagina)
    x0 = (A4_HORIZONTAL[0] - columnas * cuadro) // 2
    y0 = px(1.6)
    for f in range(filas):
        for c in range(columnas):
            if (f + c) % 2 == 0:
                d.rectangle([x0 + c * cuadro, y0 + f * cuadro, x0 + (c + 1) * cuadro - 1, y0 + (f + 1) * cuadro - 1], fill=0)
    y = y0 + filas * cuadro + 50
    texto = (f"Tablero de calibración · {esquinas_internas[0]} x {esquinas_internas[1]} esquinas interiores · "
             f"cuadros de {cuadro / PPP * 25.4:.1f} mm · imprimir al 100 % y pegar sobre cartón rígido y plano")
    d.text((A4_HORIZONTAL[0] // 2, y), texto, font=fuente(44), fill=0, anchor="ma")
    return pagina


def main():
    cfg = vision.cargar_config()
    CARPETA_SALIDA.mkdir(exist_ok=True)
    paginas = [pagina_marca(int(i), m["nombre"], cfg["lado_marca_cm"])
               for i, m in sorted(cfg["marcas"].items(), key=lambda kv: int(kv[0]))]
    ruta_marcas = CARPETA_SALIDA / "marcas_aruco_A4.pdf"
    paginas[0].save(ruta_marcas, save_all=True, append_images=paginas[1:], resolution=PPP)
    ruta_tablero = CARPETA_SALIDA / "tablero_calibracion_A4.pdf"
    pagina_tablero(cfg["esquinas_tablero"], cfg["lado_cuadro_tablero_mm"]).save(ruta_tablero, resolution=PPP)
    print(f"{len(paginas)} marcas -> {ruta_marcas}")
    print(f"Tablero -> {ruta_tablero}")


if __name__ == "__main__":
    main()
