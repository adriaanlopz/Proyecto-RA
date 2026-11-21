"""Avisos por consola: para probar sin Telegram. Las fotos y los planos ya los guarda la misión en datos/avisos."""
from avisos.mensajes import plano as texto_plano
from avisos.notificador import Notificador
from nucleo.salida import escribir


class NotificadorConsola(Notificador):
    """Imprime los avisos. Con respuestas_automaticas ({tipo: decisión}) contesta solo, para las pruebas."""

    def __init__(self, carpeta_datos, respuestas_automaticas=None, silencioso=False):
        self.carpeta = carpeta_datos
        self.respuestas = dict(respuestas_automaticas or {})
        self.silencioso = silencioso
        self.pendientes = []
        self.enviados = []

    def _escribir(self, texto, tipo="info"):
        if not self.silencioso:
            for linea in texto_plano(texto).splitlines():
                escribir(f"    │ {linea}", tipo)

    async def enviar_texto(self, texto):
        """No se imprime: la misión ya registra en la consola todo lo que avisa por texto."""
        self.enviados.append(("texto", texto))

    async def enviar_alerta(self, anomalia, texto, foto=None, plano=None):
        self.enviados.append(("alerta", anomalia.id, texto))
        self._escribir(texto + "\n[ ✅ Atendida ]  [ 👍 Es normal ]", "alerta")
        if anomalia.tipo in self.respuestas:
            self.pendientes.append((anomalia.id, self.respuestas[anomalia.tipo], "automática"))

    async def enviar_imagen(self, png, texto):
        self.enviados.append(("imagen", texto))

    async def enviar_documento(self, nombre, datos, texto):
        self.enviados.append(("documento", nombre, texto))

    async def leer_decisiones(self):
        decisiones, self.pendientes = self.pendientes, []
        return decisiones
