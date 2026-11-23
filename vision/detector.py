"""Detección de objetos con YOLO (ultralytics). Si no está instalado, no detecta nada y lo avisa una vez.

Devuelve las 80 clases que conoce el modelo (COCO), con el nombre en español. Qué clases se vigilan y cuáles no
se decide después (config.CLASES_INTRUSO y config.CLASES_IGNORADAS), no aquí.
"""

CLASES_ES = {
    "person": "persona", "bicycle": "bicicleta", "car": "coche", "motorcycle": "moto", "airplane": "avión",
    "bus": "autobús", "train": "tren", "truck": "camión", "boat": "barco", "traffic light": "semáforo",
    "fire hydrant": "boca de incendios", "stop sign": "señal de stop", "parking meter": "parquímetro",
    "bench": "banco", "bird": "pájaro", "cat": "gato", "dog": "perro", "horse": "caballo", "sheep": "oveja",
    "cow": "vaca", "elephant": "elefante", "bear": "oso", "zebra": "cebra", "giraffe": "jirafa",
    "backpack": "mochila", "umbrella": "paraguas", "handbag": "bolso", "tie": "corbata", "suitcase": "maleta",
    "frisbee": "frisbi", "skis": "esquís", "snowboard": "snowboard", "sports ball": "pelota", "kite": "cometa",
    "baseball bat": "bate", "baseball glove": "guante de béisbol", "skateboard": "monopatín",
    "surfboard": "tabla de surf", "tennis racket": "raqueta", "bottle": "botella", "wine glass": "copa",
    "cup": "taza", "fork": "tenedor", "knife": "cuchillo", "spoon": "cuchara", "bowl": "cuenco",
    "banana": "plátano", "apple": "manzana", "sandwich": "sándwich", "orange": "naranja", "broccoli": "brócoli",
    "carrot": "zanahoria", "hot dog": "perrito caliente", "pizza": "pizza", "donut": "dónut", "cake": "tarta",
    "chair": "silla", "couch": "sofá", "potted plant": "planta", "bed": "cama", "dining table": "mesa",
    "toilet": "váter", "tv": "pantalla", "laptop": "portátil", "mouse": "ratón", "remote": "mando",
    "keyboard": "teclado", "cell phone": "móvil", "microwave": "microondas", "oven": "horno",
    "toaster": "tostadora", "sink": "fregadero", "refrigerator": "nevera", "book": "libro", "clock": "reloj",
    "vase": "jarrón", "scissors": "tijeras", "teddy bear": "peluche", "hair drier": "secador",
    "toothbrush": "cepillo de dientes",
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
        """Lista de (clase en español, confianza, (x1, y1, x2, y2)) de todo lo que reconoce el modelo."""
        if self.modelo is None:
            return []
        resultado = self.modelo.predict(imagen, conf=self.confianza, verbose=False)[0]
        detecciones = []
        for caja in resultado.boxes:
            nombre = resultado.names[int(caja.cls)]
            x1, y1, x2, y2 = (float(v) for v in caja.xyxy[0])
            detecciones.append((CLASES_ES.get(nombre, nombre), float(caja.conf), (x1, y1, x2, y2)))
        return detecciones
