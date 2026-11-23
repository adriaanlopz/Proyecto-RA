# Vigilante de museo · Robots Autónomos · Equipo 05

Robot vigilante de museo sobre el iRobot Create 3, con un portátil a bordo que hace de cerebro y de cámara. En un entorno cerrado con marcas ArUco, el robot recorre las salas sin mapa previo y construye él solo un mapa topológico mediante **SLAM**. El mapa se guarda como un **gemelo digital** del museo (salas, obras y posición del robot) que se ve en 3D desde el navegador. En cada ronda compara lo que ve con el gemelo: si aparece un objeto nuevo o falta una obra, saca una foto y la envía por Telegram con **su ubicación** en el plano. Si detecta un intruso en movimiento, activa un **protocolo de persecución** con límites de velocidad, distancia y tiempo, y después vuelve a la ronda o a la base.

## Entorno de Python

El proyecto tiene su propio entorno (`.venv`, no se sube) con YOLO, el SDK del robot y lo demás. En el portátil de Adrián ya está creado; para usarlo, se antepone `.venv\Scripts\python` a los comandos, por ejemplo `.venv\Scripts\python main.py --simulado`. En otro ordenador: `python -m venv .venv` y `.venv\Scripts\python -m pip install -r requirements.txt`.

## Probarlo sin robot (simulador)

```bash
pip install -r requirements.txt
python main.py --simulado --visor
```

Hace el mapeo y dos rondas en un museo simulado de dos salas, en unos segundos. Las fotos y los planos de cada alerta quedan en `datos/avisos/` y el informe de cada ronda, en `datos/informes/`. Para ver el gemelo después de la demo: `python gemelo/servidor.py` y abrir http://localhost:8000.

## Lo que se ve

| Pieza | Qué muestra |
|---|---|
| **Visor 3D** (`--visor`, http://localhost:8000) | El museo en 3D en directo: salas, paredes, marcas, mapa aprendido, obras sobre pedestales, el robot con el portátil encima y el anillo de luz del color de su estado, su recorrido, alertas con anillos rojos que laten y el intruso con su rastro. Panel con las alertas (clic para ver la foto y el plano), los informes de cada ronda y el registro. Vistas 3D, planta y «seguir robot». Se abre desde cualquier móvil o portátil de la misma red |
| **Alerta de Telegram** | Foto con marco de cámara de seguridad (REC, hora, ronda) y recuadros de detección; texto con el tipo, la sala, la obra más cercana y las coordenadas; botones «Atendida» y «Es normal»; y el plano con una diana roja donde está el problema |
| **Persecución** | Aviso al empezar, posición cada 5 s y, al terminar, un plano con el camino que ha seguido el intruso |
| **Informe de ronda** | Página HTML con los indicadores de la ronda, el plano con el recorrido y las alertas numeradas, las tarjetas de cada alerta con su foto y el registro. Se envía por Telegram y se abre desde el visor |
| **Consola** | Registro con colores: azul para el mapa, verde para lo que va bien, amarillo para los avisos, rojo para las alertas y morado para la persecución |

Qué pasa en la demo simulada:

| Momento | Qué hace el robot |
|---|---|
| Mapeo | Encuentra las 7 marcas, crea el grafo, corrige la deriva con el cierre de bucle y guarda 4 obras de referencia |
| Ronda 1 | Aparece una mochila: la confirma y avisa con foto y ubicación. Falta la escultura: avisa al final. Entra un intruso: lo sigue 30 s e informa cada 5 s de dónde está |
| Decisión | La mochila se marca como «Es normal» y pasa a formar parte del museo |
| Ronda 2 | Ya no avisa de la mochila; sigue avisando de la escultura que falta |
| Final | Vuelve a la base y se acopla |

## Bot de Telegram

El bot avisa (alertas con foto, plano y botones «Atendida» / «Es normal», persecución e informe de cada ronda) y también **obedece**: se controla el robot desde el grupo del equipo.

| Comando o botón | Qué hace |
|---|---|
| `/estado` · 📊 Estado | Qué está haciendo, en qué sala y nodo está, batería y alertas pendientes |
| `/foto` · 📷 Foto | Foto de lo que ve en ese momento |
| `/plano` · 🗺️ Plano | Plano con el robot, el recorrido de la ronda y las alertas pendientes |
| `/alertas` · 🚨 Alertas | Las alertas pendientes, otra vez con sus botones |
| `/informe` · 📄 Informe | El informe HTML de la última ronda |
| `/ronda` · ▶️ Ronda | Empieza una ronda (con `--servicio`, el robot espera en la base) |
| `/parar` · ⛔ Parar | Se para donde está; `/seguir` (⏯️) continúa |
| `/base` · 🏠 Base | Deja lo que esté haciendo y vuelve a la base |
| `/ayuda` | Lista de comandos y botonera fija |

Durante una persecución, el grupo recibe **un solo mensaje que se va actualizando** con el plano del camino del intruso. Si una alerta lleva más de 2 minutos sin respuesta, el bot la **repite una vez** y el robot suena.

Solo atiende al chat configurado. Las órdenes que mueven el robot se pueden limitar con `TELEGRAM_AUTORIZADOS` en `.env` (ids o @usuarios separados por comas).

**Ponerlo en marcha (10 minutos):**

1. En Telegram, @BotFather → `/newbot` → nombre y usuario acabado en `bot`. Da un token.
2. Crear un grupo con el equipo y añadir el bot.
3. Copiar `.env.example` a `.env` y pegar el token en `TELEGRAM_TOKEN`.
4. Escribir algo en el grupo y ejecutar `python -m laboratorio.p08_telegram`: da el `TELEGRAM_CHAT_ID`.
5. Probarlo sin robot, con el museo simulado a velocidad real (x3) y el visor:

```bash
python main.py --simulado --tiempo-real --velocidad 3 --visor
```

En el grupo llegan las alertas del museo simulado; si se pulsa «Es normal» en la mochila, en la ronda siguiente ya no avisa. Mientras tanto se pueden probar todos los comandos.

## Pruebas

```bash
python -m unittest discover -s tests -t .
```

49 pruebas: geometría, zona vigilada, bot, mando a distancia, adaptador del Create 3 con un SDK simulado, grafo y Dijkstra, cierre de bucle, vigilancia, cámara, persecución, piloto, Telegram, mensajes, plano, fotos, informe, servidor del visor y la misión completa simulada.

## Con el Create 3

1. **Entorno:** describir las salas y paredes en `museo.json` (cm, origen en la base, eje x hacia donde mira el robot al salir). Las salas son la **zona vigilada**: no hacen falta paredes de verdad. Todo lo que la cámara vea fuera de ellas se ignora (compañeros mirando la demo, mochilas del resto de la clase), igual que las marcas que no son nuestras (`MARCAS_PROPIAS`, ids 0 a 9). Dentro de las salas se vigila todo lo que sobresale del suelo, sin ponerle nombre, así que las obras se eligen de un color que no se parezca al del suelo.
2. **Marcas:** imprimir `vision/imprimir/marcas_aruco_A4.pdf`. La **marca 0 va detrás de la base**: ancla el mapa. El resto, en las paredes, de forma que cada una se vea desde otra (a menos de 3 m).
3. **Cámara:** calibrar la webcam con el portátil ya montado (`python vision/calibrar_camara.py`) y medir su altura en `config.py` (`CAMARA_ALTURA_CM`).
4. **Telegram:** ver la sección «Bot de Telegram». Sin `.env`, los avisos salen por consola.
5. **Ejecutar** con el robot en la base:

```bash
python main.py --visor                 # mapeo y 1 ronda
python main.py --solo-rondas --rondas 3  # con el mapa ya guardado
```

## Estructura

| Carpeta | Qué contiene |
|---|---|
| `main.py` | Arranque: simulado o con el robot, visor y número de rondas |
| `config.py` | Todos los parámetros (cm, grados, segundos) |
| `museo.json` | Salas y paredes del entorno real |
| `nucleo/` | Tipos comunes (pose, marca vista, objeto visto) y geometría |
| `robot/` | Interfaz del robot, adaptador del Create 3 (mismas llamadas y calibración IR que la Lab 02) y piloto reactivo |
| `vision/` | Cámara, marcas ArUco y calibración, objetos sin nombre por el suelo (distancia y tamaño), personas con YOLO, movimiento y marco de las fotos |
| `mapa/` | Grafo con Dijkstra, localización con marcas y SLAM topológico con cierre de bucle |
| `gemelo/` | Gemelo digital en JSON, visor 3D web y su servidor |
| `vigilancia/` | Objetos nuevos y desaparecidos, y su ubicación en el plano |
| `persecucion/` | Protocolo de persecución (máquina de estados) y su ejecución |
| `avisos/` | Telegram con botones, consola, textos de los avisos, plano en PNG e informe HTML de cada ronda |
| `mision/` | Exploración, rondas, máquina de estados de la misión y mando a distancia por Telegram |
| `simulador/` | Museo, robot y cámara simulados, y métricas de error |
| `tests/` | Pruebas automáticas |
| `laboratorio/` | Pruebas con el robot real y guía por sesiones |

## Parámetros de la persecución (`config.py`)

| Parámetro | Valor | Por qué |
|---|---|---|
| Confirmación | 5 imágenes | Evita falsas alarmas por sombras o cambios de luz |
| Velocidad máxima | 25 cm/s | Margen de seguridad y el portátil no se desliza |
| Distancia de seguimiento | 100 cm; para a menos de 70 cm | Nunca hay contacto |
| Tiempo máximo | 30 s | Después vuelve a la ronda |
| Perdido | 3 s sin verlo, gira 360° buscándolo | |
| Avisos | Al empezar, cada 5 s y al terminar | Lo útil es saber por dónde huye |

## Limitaciones conocidas

- Los objetos se detectan porque no se parecen al suelo: uno del mismo color que el suelo no se ve. La distancia y el tamaño suponen que están apoyados en un suelo plano, y el alto solo se mide si el objeto no se confunde con el fondo.
- No se dice qué es cada objeto (YOLO falla mucho con objetos pequeños); se compara por su sitio y su tamaño.
- La detección de movimiento solo funciona con el robot parado; mientras persigue, sigue a las personas con YOLO y a lo que no tiene nombre (otro robot) por su última posición.
- El robot va a unos 0,3 m/s como mucho: sigue y documenta al intruso, no lo alcanza.
- Sin probar todavía con el robot real: ajustes de calibración, acoplamiento con el portátil encima y alcance real de las marcas.

## Reglas del equipo

- Antes de empezar a trabajar: `git pull`.
- Cada uno trabaja en las carpetas de las que es responsable.
- El token de Telegram va solo en `.env`, que nunca se sube.
- Las fotos, los vídeos y los gemelos de cada ronda van en `datos/`, que tampoco se sube.
- Solo un portátil se conecta al robot por Bluetooth; los demás prueban con el simulador.
