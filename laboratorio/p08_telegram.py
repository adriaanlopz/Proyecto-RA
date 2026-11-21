"""P08 · Telegram (sin robot): envía una alerta de prueba con foto, plano y botones, y espera la respuesta.

Si en .env aún no está TELEGRAM_CHAT_ID: escribe cualquier cosa al bot (o al grupo donde esté) y ejecuta esto;
mostrará el chat_id que hay que copiar en .env.

    python -m laboratorio.p08_telegram
"""
import asyncio
import os
import time

import requests
from dotenv import load_dotenv

import config
from avisos.plano import dibujar_plano
from avisos.telegram import NotificadorTelegram
from gemelo.gemelo import Gemelo
from laboratorio.comun import preparar_consola


def mostrar_chats(token):
    respuesta = requests.get(f"https://api.telegram.org/bot{token}/getUpdates", timeout=15).json()
    chats = {}
    for actualizacion in respuesta.get("result", []):
        mensaje = actualizacion.get("message") or actualizacion.get("my_chat_member") or {}
        chat = mensaje.get("chat")
        if chat:
            chats[chat["id"]] = chat.get("title") or chat.get("first_name")
    if not chats:
        print("No hay mensajes: escribe algo al bot (o al grupo donde lo hayas añadido) y vuelve a ejecutar esto.")
    for id_chat, nombre in chats.items():
        print(f"TELEGRAM_CHAT_ID={id_chat}   ({nombre})")


async def probar(token, chat):
    notificador = NotificadorTelegram(token, chat)
    gemelo = Gemelo.desde_museo(config.FICHERO_MUSEO)
    anomalia = gemelo.nueva_anomalia("nuevo", "mochila", 380, 70, "prueba", time.time())
    plano = dibujar_plano(gemelo, marcar=(380, 70), titulo="Prueba de aviso")
    await notificador.enviar_texto("🤖 Prueba del vigilante de museo")
    await notificador.enviar_alerta(anomalia, "🚨 PRUEBA: objeto nuevo (mochila)\n📍 Sala 2 (x = 3,8 m, y = 0,7 m)",
                                    None, plano)
    print("Alerta enviada. Pulsa «Atendida» o «Es normal» en Telegram (espero 60 s)...")
    limite = time.monotonic() + 60
    while time.monotonic() < limite:
        for id_anomalia, decision, quien in await notificador.leer_decisiones():
            print(f"Respuesta recibida: {id_anomalia} → {decision} ({quien}). Telegram funciona.")
            return
        await asyncio.sleep(2)
    print("No ha llegado ninguna respuesta en 60 s.")


def main():
    preparar_consola()
    load_dotenv()
    token, chat = os.getenv("TELEGRAM_TOKEN"), os.getenv("TELEGRAM_CHAT_ID")
    if not token:
        print("Falta TELEGRAM_TOKEN en .env (créalo con @BotFather y copia .env.example a .env).")
    elif not chat:
        mostrar_chats(token)
    else:
        asyncio.run(probar(token, chat))


if __name__ == "__main__":
    main()
