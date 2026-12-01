"""Bot de Telegram del vigilante (https://core.telegram.org/bots/api).

  - Avisos: cada alerta llega con la foto, la ubicación y dos botones, «Atendida» y «Es normal».
  - Mando: comandos (/estado, /foto, /plano, /alertas, /informe, /ronda, /base, /parar, /seguir, /ayuda) y una
    botonera fija con los mismos botones.
  - Seguridad: solo atiende al chat configurado (el grupo del equipo); las órdenes que mueven el robot se pueden
    limitar a algunas personas con TELEGRAM_AUTORIZADOS.

Todo se lee con getUpdates (consulta saliente, no hace falta abrir puertos). El token va en .env y nunca se sube.
"""
import asyncio
import json
import unicodedata

import requests

from avisos.notificador import Notificador

API = "https://api.telegram.org/bot{token}/{metodo}"
DECISIONES = {"atendida": "Atendida", "normal": "Es normal"}

COMANDOS = {
    "estado": "Qué está haciendo, dónde está y su batería",
    "foto": "Foto de lo que ve ahora mismo",
    "plano": "Plano del museo con el robot y las alertas",
    "alertas": "Alertas pendientes, con sus botones",
    "informe": "Informe de la última ronda",
    "ronda": "Empieza una ronda de vigilancia",
    "base": "Deja lo que esté haciendo y vuelve a la base",
    "parar": "Se para donde está y espera",
    "seguir": "Sigue después de /parar",
    "ayuda": "Lista de comandos y botonera",
}
ORDENES = {"ronda", "base", "parar", "seguir"}
"""Comandos que mueven el robot: se pueden limitar a las personas autorizadas."""

BOTONERA = [["📊 Estado", "📷 Foto", "🗺️ Plano"], ["🚨 Alertas", "📄 Informe", "▶️ Ronda"],
            ["⛔ Parar", "⏯️ Seguir", "🏠 Base"]]
SINONIMOS = {"start": "ayuda", "help": "ayuda", "stop": "parar", "pausa": "parar", "continuar": "seguir"}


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


def _sin_tildes(texto):
    return "".join(c for c in unicodedata.normalize("NFD", texto) if unicodedata.category(c) != "Mn")


def interpretar_comando(texto):
    """Nombre del comando de un texto («/estado», «/estado@vigilante_bot» o «📊 Estado»), o None."""
    if not texto:
        return None
    palabras = [p for p in texto.strip().split() if any(c.isalnum() for c in p)]
    if not palabras:
        return None
    palabra = _sin_tildes(palabras[0].lstrip("/").split("@")[0].lower())
    palabra = SINONIMOS.get(palabra, palabra)
    return palabra if palabra in COMANDOS else None


def interpretar_mensaje(actualizacion, chat_id):
    """{comando, quien, usuario} de un mensaje con un comando enviado en el chat configurado, o None."""
    mensaje = actualizacion.get("message")
    if not mensaje or str(mensaje.get("chat", {}).get("id")) != str(chat_id):
        return None
    comando = interpretar_comando(mensaje.get("text", ""))
    if not comando:
        return None
    remitente = mensaje.get("from", {})
    return {"comando": comando, "quien": remitente.get("first_name", "alguien"),
            "usuario": {str(remitente.get("id", "")), "@" + str(remitente.get("username", "")).lower()}}


class NotificadorTelegram(Notificador):
    def __init__(self, token, chat_id, autorizados=(), tiempo_max=15):
        self.token = token
        self.chat_id = chat_id
        self.autorizados = {a.strip().lower() for a in autorizados if a.strip()}
        self.tiempo_max = tiempo_max
        self.desplazamiento = None
        self.mensajes = {}
        self.decisiones = []
        self.comandos = []
        self.escucha_activa = False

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

    def puede_ordenar(self, usuario):
        """Sin lista de autorizados, cualquiera del grupo puede mover el robot."""
        return not self.autorizados or bool(self.autorizados & {u.lower() for u in usuario})

    async def configurar(self):
        """Registra los comandos en Telegram para que aparezcan en el menú «/» del chat."""
        lista = [{"command": c, "description": d} for c, d in COMANDOS.items()]
        await self._api("setMyCommands", {"commands": json.dumps(lista, ensure_ascii=False)})

    async def enviar_texto(self, texto):
        await self._api("sendMessage", {"chat_id": self.chat_id, "text": texto, "parse_mode": "HTML"})

    async def enviar_menu(self, texto):
        """Mensaje con la botonera fija (los botones escriben el comando al pulsarlos)."""
        botonera = {"keyboard": [[{"text": t} for t in fila] for fila in BOTONERA], "resize_keyboard": True,
                    "is_persistent": True}
        await self._api("sendMessage", {"chat_id": self.chat_id, "text": texto, "parse_mode": "HTML",
                                        "reply_markup": json.dumps(botonera)})

    async def enviar_imagen(self, imagen, texto):
        jpeg = imagen[:2] == b"\xff\xd8"
        archivo = ("foto.jpg", imagen, "image/jpeg") if jpeg else ("plano.png", imagen, "image/png")
        await self._api("sendPhoto", {"chat_id": self.chat_id, "caption": texto, "parse_mode": "HTML"},
                        {"photo": archivo})

    async def enviar_album(self, fotos):
        """Varias fotos (bytes jpg, pie) en un solo mensaje (álbum de hasta 10). Una sola: foto normal."""
        fotos = list(fotos)[:10]
        if not fotos:
            return
        if len(fotos) == 1:
            await self.enviar_imagen(*fotos[0])
            return
        media = [{"type": "photo", "media": f"attach://foto{i}", "caption": pie} for i, (_, pie) in enumerate(fotos)]
        archivos = {f"foto{i}": (f"foto{i}.jpg", datos, "image/jpeg") for i, (datos, _) in enumerate(fotos)}
        await self._api("sendMediaGroup", {"chat_id": self.chat_id, "media": json.dumps(media)}, archivos)

    async def enviar_seguimiento(self, imagen, texto):
        mensaje = await self._api("sendPhoto", {"chat_id": self.chat_id, "caption": texto, "parse_mode": "HTML"},
                                  {"photo": ("seguimiento.png", imagen, "image/png")})
        return mensaje.get("message_id") if mensaje else None

    async def actualizar_seguimiento(self, identificador, imagen, texto):
        """Sustituye la foto y el pie del mensaje de seguimiento: el grupo ve un solo mensaje que se mueve."""
        if identificador is None:
            return
        medio = {"type": "photo", "media": "attach://plano", "caption": texto, "parse_mode": "HTML"}
        await self._api("editMessageMedia", {"chat_id": self.chat_id, "message_id": identificador,
                                             "media": json.dumps(medio)},
                        {"plano": ("seguimiento.png", imagen, "image/png")})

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

    async def _atender_boton(self, actualizacion):
        id_anomalia, decision, quien, id_consulta = actualizacion
        self.decisiones.append((id_anomalia, decision, quien))
        await self._api("answerCallbackQuery", {"callback_query_id": id_consulta,
                                                "text": f"Anotado: {DECISIONES[decision]}"})
        if id_anomalia in self.mensajes:
            await self._api("editMessageReplyMarkup", {"chat_id": self.chat_id,
                                                       "message_id": self.mensajes.pop(id_anomalia),
                                                       "reply_markup": json.dumps({"inline_keyboard": []})})
            await self.enviar_texto(f"☑️ <b>{id_anomalia}</b>: {DECISIONES[decision]} ({quien})")

    async def sondear(self):
        """Lee de Telegram las pulsaciones de botones y los comandos nuevos y los guarda en sus buzones."""
        datos = {"timeout": 0, "allowed_updates": json.dumps(["callback_query", "message"])}
        if self.desplazamiento is not None:
            datos["offset"] = self.desplazamiento
        for actualizacion in await self._api("getUpdates", datos) or []:
            self.desplazamiento = actualizacion["update_id"] + 1
            boton = interpretar_actualizacion(actualizacion)
            if boton:
                await self._atender_boton(boton)
                continue
            comando = interpretar_mensaje(actualizacion, self.chat_id)
            if comando:
                self.comandos.append(comando)

    async def leer_decisiones(self):
        if not self.escucha_activa:
            await self.sondear()
        decisiones, self.decisiones = self.decisiones, []
        return decisiones

    async def leer_comandos(self):
        await self.sondear()
        comandos, self.comandos = self.comandos, []
        return comandos
