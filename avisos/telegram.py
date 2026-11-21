"""Avisos por Telegram con la API de bots (https://core.telegram.org/bots/api).

Cada alerta llega con la foto, la ubicación y dos botones: «Atendida» y «Es normal». Las respuestas se leen con
getUpdates (consulta saliente, no hace falta abrir puertos). El token se lee de .env y nunca se sube al repositorio.
"""
import asyncio
import json

import requests

from avisos.notificador import Notificador

API = "https://api.telegram.org/bot{token}/{metodo}"
DECISIONES = {"atendida": "Atendida", "normal": "Es normal"}


def teclado(id_anomalia):
    """Botones de una alerta. El dato de cada botón es «decisión|id de la anomalía»."""
    return {"inline_keyboard": [[{"text": "✅ Atendida", "callback_data": f"atendida|{id_anomalia}"},
                                 {"text": "👍 Es normal", "callback_data": f"normal|{id_anomalia}"}]]}


def interpretar_actualizacion(actualizacion):
    """(id de anomalía, decisión, quién, id de la consulta) de una pulsación de botón, o None."""
    consulta = actualizacion.get("callback_query")
    if not consulta or "|" not in consulta.get("data", ""):
        return None
    decision, id_anomalia = consulta["data"].split("|", 1)
    if decision not in DECISIONES:
        return None
    quien = consulta.get("from", {}).get("first_name", "alguien")
    return id_anomalia, decision, quien, consulta.get("id")


class NotificadorTelegram(Notificador):
    def __init__(self, token, chat_id, tiempo_max=15):
        self.token = token
        self.chat_id = chat_id
        self.tiempo_max = tiempo_max
        self.desplazamiento = None
        self.mensajes = {}

    def _llamar(self, metodo, datos=None, archivos=None):
        respuesta = requests.post(API.format(token=self.token, metodo=metodo), data=datos, files=archivos,
                                  timeout=self.tiempo_max)
        respuesta.raise_for_status()
        return respuesta.json().get("result")

    async def _api(self, metodo, datos=None, archivos=None):
        try:
            return await asyncio.to_thread(self._llamar, metodo, datos, archivos)
        except (requests.RequestException, ValueError) as error:
            print(f"[Telegram] No se ha podido llamar a {metodo}: {error}")
            return None

    async def enviar_texto(self, texto):
        await self._api("sendMessage", {"chat_id": self.chat_id, "text": texto, "parse_mode": "HTML"})

    async def enviar_imagen(self, png, texto):
        await self._api("sendPhoto", {"chat_id": self.chat_id, "caption": texto, "parse_mode": "HTML"},
                        {"photo": ("plano.png", png, "image/png")})

    async def enviar_documento(self, nombre, datos, texto):
        await self._api("sendDocument", {"chat_id": self.chat_id, "caption": texto, "parse_mode": "HTML"},
                        {"document": (nombre, datos, "text/html")})

    async def enviar_alerta(self, anomalia, texto, foto=None, plano=None):
        datos = {"chat_id": self.chat_id, "caption": texto, "parse_mode": "HTML",
                 "reply_markup": json.dumps(teclado(anomalia.id))}
        if foto:
            mensaje = await self._api("sendPhoto", datos, {"photo": ("foto.jpg", foto, "image/jpeg")})
        else:
            datos["text"] = datos.pop("caption")
            mensaje = await self._api("sendMessage", datos)
        if mensaje:
            self.mensajes[anomalia.id] = mensaje.get("message_id")
        if plano:
            await self.enviar_imagen(plano, f"🗺️ <b>{anomalia.id}</b>: ubicación en el plano")

    async def leer_decisiones(self):
        datos = {"timeout": 0, "allowed_updates": json.dumps(["callback_query"])}
        if self.desplazamiento is not None:
            datos["offset"] = self.desplazamiento
        actualizaciones = await self._api("getUpdates", datos) or []
        decisiones = []
        for actualizacion in actualizaciones:
            self.desplazamiento = actualizacion["update_id"] + 1
            interpretada = interpretar_actualizacion(actualizacion)
            if not interpretada:
                continue
            id_anomalia, decision, quien, id_consulta = interpretada
            decisiones.append((id_anomalia, decision, quien))
            await self._api("answerCallbackQuery", {"callback_query_id": id_consulta,
                                                    "text": f"Anotado: {DECISIONES[decision]}"})
            if id_anomalia in self.mensajes:
                await self._api("editMessageReplyMarkup", {"chat_id": self.chat_id,
                                                           "message_id": self.mensajes.pop(id_anomalia),
                                                           "reply_markup": json.dumps({"inline_keyboard": []})})
                await self.enviar_texto(f"☑️ <b>{id_anomalia}</b>: {DECISIONES[decision]} ({quien})")
        return decisiones
