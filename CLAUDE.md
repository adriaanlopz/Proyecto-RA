# Robot vigilante de museo · Equipo 05 (Robots Autónomos, UIE)

Contexto para Claude Code y cualquier otra IA o persona del equipo: qué es esto, cómo se trabaja, **qué funciona, qué
está en desarrollo y qué no funciona**. El detalle técnico está en `README.md` y las medidas con el robot real, en
`laboratorio/resultados.md` (con imágenes en `laboratorio/imagenes/`).

Leyenda de estado: **✅ VALIDADO** (probado con el robot real) · **🟡 EN DESARROLLO** (funciona en parte o solo en el
simulador) · **❌ NO FUNCIONA / DESCARTADO** (no usarlo tal cual).

## Qué es

iRobot Create 3 (`C3_UIEC_Grupo5`, por Bluetooth con `irobot_edu_sdk`) con un portátil encima que hace de cerebro y de
cámara. Hace rondas por un museo montado con paredes de cartón y, sin saber qué es cada cosa:
- avisa de lo que no estaba en la primera ronda y de lo que falta, con foto, sala, obra más cercana y tamaño;
- persigue a personas y a cualquier cosa que se mueva (otro robot), dentro de unos límites;
- lo cuenta todo por Telegram y en un visor 3D (gemelo digital) que se abre desde otros portátiles de la red.

## Reglas del repositorio

- **Claude no aparece como colaborador**: commits con la identidad de Git de cada uno, **sin** «Co-Authored-By:
  Claude», sin apps ni Actions de Claude.
- **No subir nada sin validar con Adrián**: el equipo trabaja con lo que hay en GitHub; si algo no está probado, se
  sube marcado como 🟡 o ❌ aquí y en `laboratorio/resultados.md`.
- **Nunca se sube `.env`** (token del bot de Telegram; se pide a Adrián por privado). `datos/` tampoco (capturas con
  personas y ficheros generados).
- Todo en español. En los documentos, sin guion largo (—).
- Antes de subir: `python -m unittest discover -s tests -t .` tiene que dar OK (ahora 59 pruebas).

## Puesta en marcha (Windows)

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m unittest discover -s tests -t .
.venv\Scripts\python main.py --simulado --visor
```

Con el robot: Bluetooth del portátil encendido, robot encendido y ninguna app de iRobot conectada a él (solo admite una
conexión). Si da «Unreachable», **reiniciar el robot** (botón central 10 s y volver a ponerlo en la base). El
portátil, cerca del centro del circuito: lejos se corta el Bluetooth.

## Estado por partes (24/11/2026)

### Sistema completo (código)

| Parte | Estado | Notas |
|---|---|---|
| Simulador, misión completa simulada, gemelo, visor 3D, Telegram, informes | ✅ en simulador | `main.py --simulado --visor`. Con el robot real aún no se ha hecho una misión entera |
| Objetos sin nombre (`vision/suelo.py`): lo que sobresale del suelo, con distancia y tamaño | ✅ | 10 cm de error a 1,5 y 2 m (P04) |
| Comparación solo por posición, avisos con tamaño, persecución por movimiento | ✅ en simulador y mini ronda | Mini ronda con la webcam: nuevo, falta y persecución sin falsas alarmas |
| Mapa por SLAM con marcas ArUco (`mision/exploracion.py`) | 🟡 solo simulador | Faltan las marcas impresas (`vision/imprimir/marcas_aruco_A4.pdf`, 15 cm) |

### Robot real

| Parte | Estado | Notas |
|---|---|---|
| Conexión, IR (sensor central recalibrado), odometría | ✅ | P01, P02, P03 |
| Base de carga | ✅ | 3 de 3, también desde 2 m (P07). `desacoplar` tiene límite de 45 s porque el SDK a veces no responde |
| Movimientos propios con rampas (`robot/create3.py`) | ✅ | Giro de 360° con −0,1° de error |
| Cámara: altura 35 cm, calibración 0,59 px | ✅ | Portátil **recto y centrado**, pantalla en el borde de atrás |
| Rodear obstáculos (`robot/piloto.py`) | 🟡 | Lo rodea; con el portátil encima rozó la esquina. Márgenes subidos (parada 25, frenada 40) **sin volver a probar** |
| Modo sin portátil (`laboratorio/comun.modo_sin_portatil`) | ✅ | Robot solo: 15 cm/s, frenada casi inmediata, parada a 15 cm |

### Circuito real (24/11 tarde: mesas tumbadas y cajas, misma forma en L, dos salas)

El circuito se rehízo con mesas tumbadas y cajas (no se mueven). Todo lo medido antes en el circuito de cartón
(P10, P11, P12 y sus coordenadas) **ya no vale** para este circuito.

| Parte | Estado | Notas |
|---|---|---|
| `museo.json` | ✅ medido por choques (validado por Adrián) | Error de unos 5 cm. Dos tramos deducidos (ver `estado_del_plano` y `paredes_nota`). Salas puestas por la forma, sin confirmar |
| P15 seguir los bordes chocando por la derecha (`laboratorio/p15_bordes.py`) | ✅ | 8 cm/s, sale de la base marcha atrás 30 cm + media vuelta. Guarda los datos cada 20 s y al final, con fecha. `--continuar <json>` sigue una vuelta cortada. Modo IR a distancia (`--con-ir`): 🟡 |
| P16 ronda por el borde con el plano (`laboratorio/p16_ronda_borde.py`) | ✅ a 15 cm/s | Ruta a 5 cm de las paredes (11 cm en extremos y esquinas), posición corregida con el IR de la derecha, escudo de IR a 4 cm. Vuelta completa: 16,9 m en 153 s, 0 paradas. A 30 cm/s sin probar con los últimos cambios |
| P17 vigilar las salas con el plano (`laboratorio/p17_vigilar_salas.py`, `laboratorio/navegacion.py`) | 🟡 EN DESARROLLO | Sale de la base, va por A* a dinosaurios, detrás del cubo y Da Vinci, vigila (giro de 360°) y vuelve. En el robot: hizo la ronda entera, pero **no se acopla** al volver y vio obstáculos que no había dentro de Da Vinci (posición desviada). Esquiva obstáculos nuevos replanificando (probado en el simulador). Adrián no lo da por bueno todavía |
| Cubo de agua y margen de la esquina de Da Vinci en `museo.json` | 🟡 | Cubo en (103, 80), radio 16, medido con los IR en P17. `margenes_extra`: el extremo de la pared central de Da Vinci se rodea con más margen. La copia de oro del plano no los tiene |
| Plano a partir de los choques (`laboratorio/mapa_choques.py`) | ✅ | Endereza cada vuelta por separado (la 2.ª venía girada 22°). Plano final: `laboratorio/mapeos/plano_mesas.py` |
| Datos de las vueltas | ✅ | `laboratorio/mapeos/bordes_20261124_172958.json` y `..._173700.json` |
| Copia de seguridad del plano | ✅ | `laboratorio/mapeos/museo_mesas_2026-11-24_ORO.json` (solo lectura). **No tocarla**: si `museo.json` se estropea, se copia de aquí |
| P12 ruta guiada, P11, P10 | ❌ para este circuito | Eran del circuito de cartón |
| P13/P14 enseñar una ruta con el teclado y repetirla (`ruta_ensenada.py`) | ❌ descartado | Iba muy mal en el robot; se deja el código por si sirve |
| Vista en directo del mapa (`laboratorio/en_directo.py`) | ✅ | Ventana y web en `http://<ip del portátil>:8001`; P15 empieza con el plano en blanco |
| Bluetooth | 🟡 | Se corta si el portátil está lejos; al cortarse, el robot sigue con la última velocidad. Portátil en el centro |

## Origen y ejes del plano

Origen (0, 0): el robot recién salido de la base, mirando hacia la sala (eje x). El eje y positivo va hacia la pared de
arriba del dibujo de Adrián. Medidas en cm; las baldosas del suelo miden 60 cm. `python -m laboratorio.plano_circuito`
dibuja el plano.

## Pendiente (en este orden)

1. Confirmar las salas del plano nuevo y llevar el robot a cada una con el plano medido.
2. Calibrado y punto de recalibrado (aplazado por Adrián).
3. Repetir con el portátil encima (márgenes grandes), poner las marcas ArUco y hacer la misión completa.
4. Informe final: entrega el 08/12/2026 a las 14:00.

## Cómo se trabaja en el laboratorio

Uno coloca el robot y dice «ya»; la IA lanza la prueba (`python -m laboratorio.pNN_...`), lee la consola y mira las
imágenes de `datos/recorridos/`. Las pruebas con robot se desconectan solas al acabar. La batería del portátil dura
poco: enchufado siempre que el robot no lo lleve encima. Cada resultado se apunta en `laboratorio/resultados.md`.
