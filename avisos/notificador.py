"""Interfaz de los avisos y elección del canal (Telegram si está configurado, consola si no).

Los textos llegan en el HTML sencillo de Telegram (<b>, <i>); la consola los muestra en texto plano.
"""
import os

from dotenv import load_dotenv


class Notificador:
    """Canal por el que el robot avisa a las personas y recibe sus decisiones."""

    async def enviar_texto(self, texto):
        raise NotImplementedError

    async def enviar_alerta(self, anomalia, texto, foto=None, plano=None):
        """Envía una anomalía con su foto, su plano y los botones «Atendida» y «Es normal»."""
        raise NotImplementedError

    async def enviar_imagen(self, png, texto):
        """Envía una imagen con un pie de texto (por ejemplo, el plano de la ronda)."""
        await self.enviar_texto(texto)

    async def enviar_documento(self, nombre, datos, texto):
        """Envía un fichero (por ejemplo, el informe HTML de la ronda)."""
        await self.enviar_texto(texto)

    async def enviar_seguimiento(self, imagen, texto):
        """Mensaje con imagen que se irá actualizando (seguimiento del intruso). Devuelve su identificador."""
        await self.enviar_imagen(imagen, texto)
        return None

    async def actualizar_seguimiento(self, identificador, imagen, texto):
        """Cambia la imagen y el texto del mensaje de seguimiento (si el canal no puede, no hace nada)."""

    async def leer_decisiones(self):
        """Lista de (id de anomalía, decisión, quién) recibidas desde la última llamada."""
        return []

    async def leer_comandos(self):
        """Lista de comandos recibidos ({comando, quien, usuario}). Solo el bot de Telegram los recibe."""
        return []

    async def enviar_menu(self, texto):
        """Mensaje con la botonera de comandos (en la consola, un texto normal)."""
        await self.enviar_texto(texto)

    async def configurar(self):
        """Preparación del canal al empezar la misión (registrar los comandos en Telegram)."""

    def puede_ordenar(self, usuario):
        return True


def crear_notificador(carpeta_datos, respuestas_automaticas=None):
    """Telegram si hay TELEGRAM_TOKEN y TELEGRAM_CHAT_ID en .env; si no, avisos por consola."""
    load_dotenv()
    token, chat = os.getenv("TELEGRAM_TOKEN"), os.getenv("TELEGRAM_CHAT_ID")
    if token and chat:
        from avisos.telegram import NotificadorTelegram
        return NotificadorTelegram(token, chat, os.getenv("TELEGRAM_AUTORIZADOS", "").split(","))
    from avisos.consola import NotificadorConsola
    return NotificadorConsola(carpeta_datos, respuestas_automaticas)
