# Vigilante de museo

Robot de vigilancia para un museo cerrado. Un iRobot Create 3 con un portátil encima hace de base y de cámara: recorre las salas, memoriza lo que hay en cada una y, en las rondas siguientes, avisa de objetos nuevos, obras que faltan y personas dentro del circuito.

Cada aviso llega a Telegram con foto y ubicación en el plano, y el recorrido se ve en un gemelo digital 3D y en un mapa en directo, accesibles desde cualquier equipo de la misma red.

## Funcionalidades

| Función | Descripción | Estado |
|---|---|---|
| Memorizar | La primera ronda guarda las obras de cada sala por posición y tamaño | Probado con el robot real |
| Objetos nuevos | Detecta objetos sobre el suelo que no estaban en la referencia | Probado con el robot real |
| Obras retiradas | Detecta obras de la referencia que ya no aparecen | Probado con el robot real |
| Intrusos | Detecta personas o movimiento dentro del circuito, con YOLOv8n | Probado con la cámara |
| Persecución por tramos | Sigue a la persona con límites de velocidad, distancia y tiempo | Implementado y probado con el robot real |
| Esquiva | Replanifica la ruta sobre el plano cuando algo bloquea el camino | Probado con el robot real |
| Acoplamiento | Vuelve a la base y se acopla, con hasta tres intentos | Probado con el robot real |
| Avisos | Resumen de la ronda por Telegram, con foto, coordenadas y botones | Implementado |
| Gemelo digital | Visor 3D y mapa 2D en directo desde la red local | Implementado |

## Requisitos

- Python 3.12 o superior.
- Para el robot real: iRobot Create 3 con Bluetooth, webcam y el SDK `irobot_edu_sdk`.
- Para los avisos: un bot de Telegram (opcional; sin él, los avisos salen por consola).

## Puesta en marcha

```bash
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
```

En macOS o Linux, usar `source .venv/bin/activate` y `python` en lugar de `.venv\Scripts\python`.

## Probarlo sin robot

El simulador hace el mapeo y dos rondas sobre un museo de dos salas, en unos segundos:

```bash
python main.py --simulado --visor
```

Las fotos y los planos de cada alerta quedan en `datos/avisos/`, y el informe de cada ronda, en `datos/informes/`. Para abrir el gemelo después de la simulación: `python gemelo/servidor.py` y entrar en http://localhost:8000.

## Con el robot real

1. **Entorno:** describir las salas y paredes en `museo.json` (cm, origen en la base, eje x hacia donde mira el robot al salir). Las salas definen la zona vigilada; todo lo que la cámara ve fuera de ellas se ignora.
2. **Cámara:** calibrar la webcam con el portátil ya montado (`python vision/calibrar_camara.py`) y medir su altura en `config.py` (`CAMARA_ALTURA_CM`).
3. **Telegram** (opcional): ver la sección siguiente.
4. **Ejecutar** con el robot en la base:

```bash
python main.py --visor                    # memorización y una ronda
python main.py --solo-rondas --rondas 3   # con la referencia ya guardada
```

Solo un equipo puede conectarse al robot por Bluetooth a la vez; el resto puede usar el simulador.

## Bot de Telegram

El bot envía las alertas (foto, plano y botones «Atendida» y «Es normal») y el informe de cada ronda. También acepta comandos para controlar el robot desde el chat:

| Comando | Qué hace |
|---|---|
| `/estado` | Actividad, sala, batería y alertas pendientes |
| `/foto` | Foto de lo que ve la cámara en ese momento |
| `/plano` | Plano con el robot, la ronda y las alertas pendientes |
| `/alertas` | Alertas pendientes, con sus botones |
| `/informe` | Informe HTML de la última ronda |
| `/ronda` | Empieza una ronda (con `--servicio`, el robot espera en la base) |
| `/parar` · `/seguir` | Detiene el robot donde está y lo reanuda |
| `/base` | Deja lo que esté haciendo y vuelve a la base |
| `/ayuda` | Lista de comandos |

**Puesta en marcha (unos 10 minutos):**

1. Crear el bot con @BotFather (`/newbot`) y guardar el token.
2. Crear un chat o grupo y añadir el bot.
3. Copiar `.env.example` a `.env` y pegar el token en `TELEGRAM_TOKEN`.
4. Escribir algo en el chat y ejecutar `python -m field_tests.p08_telegram`, que muestra el `TELEGRAM_CHAT_ID` para copiar en `.env`.
5. Probar con el museo simulado a velocidad real (x3) y el visor:

```bash
python main.py --simulado --tiempo-real --velocidad 3 --visor
```

El archivo `.env` contiene el token del bot y nunca debe subirse al repositorio. `TELEGRAM_AUTORIZADOS` en `.env` limita quién puede dar órdenes al robot.

## Pruebas

```bash
python -m unittest discover -s tests -t .
```

Cubren geometría, zona vigilada, bot, mando a distancia, adaptador del Create 3 con un SDK simulado, grafo y Dijkstra, cierre de bucle, vigilancia, cámara, persecución, piloto, Telegram, plano, fotos, informes, servidor del visor y la misión completa simulada.

## Estructura

| Carpeta | Contenido |
|---|---|
| `main.py` | Arranque: simulado o con el robot, visor y número de rondas |
| `config.py` | Parámetros (cm, grados, segundos) |
| `museo.json` | Salas y paredes del entorno real |
| `nucleo/` | Tipos comunes (pose, marca vista, objeto visto) y geometría |
| `robot/` | Interfaz del robot, adaptador del Create 3 y piloto reactivo |
| `vision/` | Cámara, calibración, objetos sobre el suelo, personas con YOLO y movimiento |
| `mapa/` | Grafo con Dijkstra, localización y cierre de bucle |
| `gemelo/` | Gemelo digital en JSON, visor 3D web y su servidor |
| `vigilancia/` | Objetos nuevos y desaparecidos, y su ubicación en el plano |
| `persecucion/` | Protocolo de persecución (máquina de estados) |
| `avisos/` | Telegram, consola, textos de los avisos, plano en PNG e informe HTML |
| `mision/` | Exploración, rondas, máquina de estados y mando a distancia |
| `simulador/` | Museo, robot y cámara simulados |
| `tests/` | Pruebas automáticas |
| `field_tests/` | Pruebas con el robot real y notas de cada sesión |

## Parámetros de la persecución

| Parámetro | Valor | Motivo |
|---|---|---|
| Confirmación | 5 imágenes | Evita falsas alarmas por sombras o cambios de luz |
| Velocidad máxima | 20 cm/s con portátil; 30 cm/s sin él | Estabilidad del portátil |
| Distancia de seguimiento | 60 cm por tramo; para a unos 80 cm | Nunca hay contacto |
| Tiempo máximo | 45 s | Después vuelve a la ronda |
| Persona perdida | 3 s sin verla: gira 360° buscándola | |
| Avisos | Al empezar, cada 5 s y al terminar | Saber por dónde huye |

## Limitaciones conocidas

- Los objetos se detectan por contraste con el suelo: uno del mismo color que el suelo no se ve. La distancia y el tamaño suponen que el objeto está apoyado en un suelo plano.
- No se identifica qué es cada objeto; se compara por su posición y su tamaño.
- La detección de movimiento solo funciona con el robot parado; mientras persigue, sigue a personas con YOLO y a lo que no tiene nombre por su última posición.
- El plano del museo se mide a mano y se corrige con los choques del robot. No hay SLAM en la misión real.
- La misión real no vuelve a la base cuando la batería baja; esa comprobación solo existe en el simulador.
- La batería del portátil limita la duración de la ronda con cámara.
- El visor 3D descarga Three.js desde un CDN, así que necesita Internet.
