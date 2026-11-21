"""Detección de objetos con YOLO (ultralytics). Si no está instalado, no detecta nada y lo avisa una vez."""

CLASES_ES = {
    "person": "persona", "backpack": "mochila", "handbag": "bolso", "suitcase": "maleta", "chair": "silla",
    "vase": "jarrón", "potted plant": "planta", "teddy bear": "peluche", "bottle": "botella", "cup": "taza",
    "book": "libro", "clock": "reloj", "laptop": "portátil", "umbrella": "paraguas", "sports ball": "pelota",
    "bench": "banco", "tv": "pantalla", "dog": "perro", "cat": "gato",
}


class DetectorObjetos:
    """Envuelve un modelo YOLO pequeño (yolov8n, unos 6 MB) que se descarga solo la primera vez."""

    def __init__(self, modelo="yolov8n.pt", confianza=0.45):
        self.confianza = confianza
        try:
            from ultralytics import YOLO
            self.modelo = YOLO(modelo)
        except ImportError:
            self.modelo = None
            print("[Visión] ultralytics no está instalado: no se detectarán objetos (pip install ultralytics).")

    def detectar(self, imagen):
        """Lista de (clase en español, confianza, (x1, y1, x2, y2)) de las clases conocidas."""
        if self.modelo is None:
            return []
        resultado = self.modelo.predict(imagen, conf=self.confianza, verbose=False)[0]
        detecciones = []
        for caja in resultado.boxes:
            nombre = resultado.names[int(caja.cls)]
            if nombre in CLASES_ES:
                x1, y1, x2, y2 = (float(v) for v in caja.xyxy[0])
                detecciones.append((CLASES_ES[nombre], float(caja.conf), (x1, y1, x2, y2)))
        return detecciones
