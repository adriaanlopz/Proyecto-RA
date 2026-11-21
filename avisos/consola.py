"""Avisos por consola: para probar sin Telegram. Guarda las fotos y los planos en datos/avisos."""
from pathlib import Path

from avisos.notificador import Notificador
from nucleo.salida import escribir


class NotificadorConsola(Notificador):
    """Imprime los avisos. Con respuestas_automaticas ({tipo: decisión}) contesta solo, para las pruebas."""

    def __init__(self, carpeta_datos, respuestas_automaticas=None, silencioso=False):
        self.carpeta = Path(carpeta_datos) / "avisos"
        self.respuestas = dict(respuestas_automaticas or {})
        self.silencioso = silencioso
        self.pendientes = []
        self.enviados = []

    def _escribir(self, texto):
        if not self.silencioso:
            escribir(texto)

    async def enviar_texto(self, texto):
        self.enviados.append(("texto", texto))
        self._escribir(f"[AVISO] {texto}")

    async def enviar_alerta(self, anomalia, texto, foto=None, plano=None):
        self.carpeta.mkdir(parents=True, exist_ok=True)
        for sufijo, datos in (("foto", foto), ("plano", plano)):
            if datos:
                (self.carpeta / f"{anomalia.id}_{sufijo}.{'jpg' if sufijo == 'foto' else 'png'}").write_bytes(datos)
        self.enviados.append(("alerta", anomalia.id, texto))
        self._escribir(f"[ALERTA {anomalia.id}] {texto}  [Atendida] [Es normal]")
        if anomalia.tipo in self.respuestas:
            self.pendientes.append((anomalia.id, self.respuestas[anomalia.tipo], "automática"))

    async def leer_decisiones(self):
        decisiones, self.pendientes = self.pendientes, []
        return decisiones
