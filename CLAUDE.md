# Robot vigilante de museo · Equipo 05 (Robots Autónomos, UIE)

Contexto para Claude Code (y para cualquiera del equipo): qué es esto, cómo se trabaja y en qué punto está. El detalle
técnico está en `README.md` y las medidas con el robot real, en `laboratorio/resultados.md`.

## Qué es

iRobot Create 3 (`C3_UIEC_Grupo5`, por Bluetooth con `irobot_edu_sdk`) con un portátil encima que hace de cerebro y de
cámara. Hace rondas por un museo montado con paredes de cartón y, sin saber qué es cada cosa:
- avisa de lo que no estaba en la primera ronda y de lo que falta, con foto, sala, obra más cercana y tamaño;
- persigue a personas y a cualquier cosa que se mueva (otro robot), dentro de unos límites;
- lo cuenta todo por Telegram y en un visor 3D (gemelo digital).

## Reglas del repositorio

- **Claude no aparece como colaborador**: commits con la identidad de Git de cada uno, **sin** líneas
  «Co-Authored-By: Claude» y sin instalar apps ni Actions de Claude.
- **Nunca se sube `.env`** (token del bot de Telegram). Se copia `.env.example` a `.env` y el token se pide a Adrián
  por privado.
- `datos/` no se sube: son capturas de la cámara (salen personas), planos y gemelos generados.
- Todo en español. En los documentos, sin guion largo (—).
- Antes de subir: `python -m unittest discover -s tests -t .` tiene que dar OK.

## Puesta en marcha (Windows)

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m unittest discover -s tests -t .
.venv\Scripts\python main.py --simulado --visor
```

YOLO descarga `yolov8n.pt` (6 MB) la primera vez. Con el robot: Bluetooth del portátil encendido, robot encendido y
ninguna app de iRobot conectada a él (solo admite una conexión).

## Decisiones importantes (no deshacer sin hablarlo)

| Tema | Decisión | Por qué |
|---|---|---|
| Objetos | **Sin nombre**: un objeto es lo que sobresale del suelo (`vision/suelo.py`). YOLO solo se usa para personas | YOLO llamaba «móvil» a casi todo |
| Comparación | Solo por **posición** (y se guarda el tamaño) | La clase no es fiable |
| Suelo | Se aprende al arrancar con la franja de abajo de la imagen: hay que arrancar con **1 m de suelo libre delante** y sin nadie | Si hay piernas, pasan por suelo |
| Obras | De un color distinto al suelo (el cartón marrón no se ve), de 10 cm o más, a 50 cm o más de las paredes | Límites del detector de suelo |
| Movimiento | Giros y avances propios con rampas (`robot/create3.py`): ronda a 10 cm/s, giro a 25°/s; la persecución, 25 cm/s y 60°/s | El portátil resbalaba y la pantalla temblaba |
| Seguridad | Parada a 25 cm, frenada a 40 cm, mínimo al perseguir 80 cm | El portátil, cuadrado, sobresale por las esquinas del robot |
| Obstáculos | Rodeo en `robot/piloto.py`: gira al lado libre, avanza 45 cm y bordea | Los campos de potencial se atascaban |
| Mapa | El circuito está fijo: `museo.json` describe salas y paredes (aproximadas por fotos, baldosas de 60 cm). Idea: dar el mapa hecho y que la primera ronda memorice | Ahorra el mapeo y batería del portátil |

## Estado (24/11/2026)

Probado con el robot real (detalle y cifras en `laboratorio/resultados.md`):

| Prueba | Resultado |
|---|---|
| P01 conexión, P02 IR (sensor central recalibrado), P03 odometría | Bien |
| P07 base de carga | 3 de 3, también desde 2 m |
| Cámara: altura 35 cm, calibración 0,59 px (fx 604) | Bien |
| P04 objetos en el suelo (10 cm de error) y mini ronda (nuevo, falta, persecución) | Bien |
| P06 piloto sin obstáculo | Unos 5 cm de error |
| P06 con obstáculo | Lo rodea, pero el portátil rozó: se ha subido el margen. **Sin probar después** |

## Pendiente

1. Probar el rodeo con el margen nuevo y el portátil **recto y centrado** (la cámara tiene que mirar hacia donde avanza).
2. Confirmar las medidas de `museo.json` con el circuito real (`python -m laboratorio.plano_circuito` dibuja el plano).
3. Prueba de recorrido por el circuito siguiendo `ruta_prueba` de `museo.json` (sin el portátil encima, por batería).
4. Imprimir y colocar las marcas ArUco (`vision/imprimir/marcas_aruco_A4.pdf`, 15 cm; la marca 0 detrás de la base).
5. P04 marcas, P05 relocalización, P09 persecución con una persona y la misión completa.
6. Informe final: entrega el 08/12/2026 a las 14:00.

## Cómo se trabaja en el laboratorio

Uno coloca las cosas y dice «ya»; Claude lanza la prueba (`python -m laboratorio.pNN_...`) y lee el resultado. Las
pruebas con robot se desconectan solas al acabar. La batería del portátil dura poco: enchufado siempre que el robot no
se mueva. Cada resultado se apunta en `laboratorio/resultados.md` (sirve para el informe).
