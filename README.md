# Museum Patrol Robot

An autonomous patrol robot for a closed museum. An iRobot Create 3 carries a laptop that acts as its brain and its camera. On the first round it memorises what is in each room. On later rounds it compares what it sees with that reference and reports new objects, missing artworks and people inside the route.

Each alert is sent to Telegram with a photo and its position on the floor plan. The route is shown in a live 3D digital twin and a 2D map, both reachable from any device on the same local network.

## Features

| Feature | Description | Status |
|---|---|---|
| Reference round | The first round stores each artwork by position and size | Tested on the real robot |
| New objects | Detects objects on the floor that were not in the reference | Tested on the real robot |
| Missing artworks | Detects reference artworks that are no longer there | Tested on the real robot |
| Intruders | Detects people or motion inside the route, using YOLOv8n | Tested with the camera |
| Chase by segments | Follows a person within speed, distance and time limits | Implemented, tested on the real robot |
| Obstacle avoidance | Replans on the floor plan when something blocks the path | Tested on the real robot |
| Docking | Returns to the charging base, with up to three attempts | Tested on the real robot |
| Alerts | Round summary on Telegram with photos, coordinates and buttons | Implemented |
| Digital twin | 3D viewer and 2D map, live on the local network | Implemented |

## Requirements

- Python 3.12 or later.
- For the real robot: an iRobot Create 3 with Bluetooth, a webcam and the `irobot_edu_sdk` package.
- For alerts: a Telegram bot (optional; without it, alerts are printed to the console).

## Setup

```bash
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
```

On macOS or Linux, use `source .venv/bin/activate` and `python` instead of `.venv\Scripts\python`.

## Run the simulator

The simulator runs the mapping step and two rounds on a two-room museum in a few seconds:

```bash
python main.py --simulado --visor
```

Photos and floor plans for each alert are saved in `datos/avisos/`, and each round's report in `datos/informes/`. To open the digital twin after a simulated run: `python gemelo/servidor.py`, then go to http://localhost:8000.

## Run with the real robot

1. **Environment:** describe the rooms and walls in `museo.json` (in cm, origin at the base, x axis pointing where the robot faces when it leaves the base). Rooms define the monitored zone; anything the camera sees outside them is ignored.
2. **Camera:** calibrate the webcam with the laptop already mounted (`python vision/calibrar_camara.py`) and set its height in `config.py` (`CAMARA_ALTURA_CM`).
3. **Telegram** (optional): see the section below.
4. **Run** with the robot on its base:

```bash
python main.py --visor                    # memorisation and one round
python main.py --solo-rondas --rondas 3   # with the stored reference
```

Only one computer can connect to the robot over Bluetooth at a time. Other machines can use the simulator.

## Telegram bot

The bot sends alerts (photo, floor plan and the buttons «Atendida» and «Es normal») and the report for each round. Messages, buttons and commands are in Spanish, the language of the museum it simulates. It also accepts commands to control the robot from the chat:

| Command | Action |
|---|---|
| `/estado` | Current activity, room, battery and pending alerts |
| `/foto` | Photo of what the camera sees right now |
| `/plano` | Floor plan with the robot, the route and pending alerts |
| `/alertas` | Pending alerts, with their buttons |
| `/informe` | HTML report of the last round |
| `/ronda` | Starts a round (with `--servicio`, the robot waits on its base) |
| `/parar` · `/seguir` | Stops the robot where it is, and resumes it |
| `/base` | Stops the current task and returns to the base |
| `/ayuda` | Command list |

**Setup (about 10 minutes):**

1. Create the bot with @BotFather (`/newbot`) and keep the token.
2. Create a chat or group and add the bot to it.
3. Copy `.env.example` to `.env` and paste the token into `TELEGRAM_TOKEN`.
4. Send a message in the chat and run `python -m field_tests.p08_telegram`, which prints the `TELEGRAM_CHAT_ID` to copy into `.env`.
5. Test without a robot, using the simulated museum at real speed (x3) and the viewer:

```bash
python main.py --simulado --tiempo-real --velocidad 3 --visor
```

`.env` holds the bot token and must never be committed. `TELEGRAM_AUTORIZADOS` in `.env` limits who can give the robot commands.

## Tests

```bash
python -m unittest discover -s tests -t .
```

The suite covers geometry, the monitored zone, the bot, remote control, the Create 3 adapter (with a simulated SDK), the graph and Dijkstra, loop closure, surveillance, the camera, the chase, the driving controller, Telegram, the floor plan, photos, reports, the viewer server and the full simulated mission.

## Project structure

| Folder | Contents |
|---|---|
| `main.py` | Entry point: simulated or real robot, viewer and number of rounds |
| `config.py` | Parameters (cm, degrees, seconds) |
| `museo.json` | Rooms and walls of the real environment |
| `nucleo/` | Shared types (pose, seen marker, seen object) and geometry |
| `robot/` | Robot interface, Create 3 adapter and reactive driving controller |
| `vision/` | Camera, calibration, floor objects, people detection (YOLO) and motion |
| `mapa/` | Graph with Dijkstra, localisation and loop closure |
| `gemelo/` | Digital twin in JSON, 3D web viewer and its server |
| `vigilancia/` | New and missing objects, and their position on the plan |
| `persecucion/` | Chase protocol (state machine) |
| `avisos/` | Telegram, console output, alert texts, floor-plan images and HTML reports |
| `mision/` | Exploration, rounds, mission state machine and remote control |
| `simulador/` | Simulated museum, robot and camera |
| `tests/` | Automated tests |
| `field_tests/` | Test scripts for the real robot, with notes and result images |

## Chase parameters

| Parameter | Value | Reason |
|---|---|---|
| Confirmation | 5 images | Avoids false alarms from shadows or light changes |
| Maximum speed | 20 cm/s with the laptop; 30 cm/s without it | Keeps the laptop stable |
| Follow distance | 60 cm per segment; stops at about 80 cm | No contact |
| Time limit | 45 s | Then returns to the round |
| Person lost | 3 s without seeing them: turns 360° to search | |
| Alerts | At the start, every 5 s, and at the end | Tells operators where the person is heading |

## Known limitations

- Objects are detected by contrast with the floor: an object the same colour as the floor is not seen. Distance and size assume the object rests on a flat floor.
- The system does not identify what an object is; it compares position and size.
- Motion detection only works while the robot is stationary. While chasing, it follows people with YOLO and tracks unnamed objects by their last known position.
- The floor plan is measured by hand and corrected with the robot's collisions. The real mission does not use SLAM.
- The real mission does not return to the base when the battery runs low; that check exists only in the simulator.
- The laptop battery limits how long a camera round can last.
- The 3D viewer loads Three.js from a CDN, so it needs internet access.
