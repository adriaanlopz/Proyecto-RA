# Vigilante de museo · Robots Autónomos · Equipo 05

Robot vigilante de museo sobre el iRobot Create 3, con un portátil a bordo que hace de cerebro y de cámara. En un entorno cerrado con marcas ArUco, el robot recorre las salas sin mapa previo y construye él solo un mapa topológico mediante SLAM. El mapa se guarda como un **gemelo digital** del museo (salas, obras y posición del robot). En cada ronda compara lo que ve con el gemelo: si aparece un objeto nuevo o falta una obra, saca una foto y la envía por Telegram con **su ubicación** en el plano. Si detecta un intruso en movimiento, activa un **protocolo de persecución** con límites de velocidad, distancia y tiempo, y después vuelve a la ronda o a la base.

## Estructura

| Carpeta | Qué contiene | Responsable |
|---|---|---|
| `main.py` | Máquina de estados de la misión: mapear, ronda, investigar, avisar, perseguir y volver a la base | |
| `config.py` | Parámetros: velocidades, distancias, tiempos y batería | |
| `robot/` | Conexión Bluetooth, movimiento, sensores y vuelta a la base | |
| `vision/` | Cámara, marcas ArUco y calibración (ya funciona), YOLO y detección de movimiento | |
| `mapa/` | SLAM topológico: nodos, aristas, cierre de bucle y Dijkstra | |
| `gemelo/` | El museo en JSON, comparación entre rondas y visor 3D | |
| `vigilancia/` | Objeto nuevo o desaparecido y su posición en el plano | |
| `persecucion/` | Protocolo de persecución | |
| `avisos/` | Telegram (y correo, si se añade) | |
| `simulador/` | Robot falso para programar sin el robot | |

## Instalación

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
```

Después se rellena `.env` con el token y el chat del bot de Telegram.

## Ejecución

```bash
python main.py
```

## Reglas del equipo

- Antes de empezar a trabajar: `git pull`.
- Cada uno trabaja en las carpetas de las que es responsable.
- El token de Telegram va solo en `.env`, que nunca se sube.
- Las fotos, los vídeos y los gemelos de cada ronda van en `datos/`, que tampoco se sube.
- Solo un portátil se conecta al robot por Bluetooth; los demás prueban con el simulador.
