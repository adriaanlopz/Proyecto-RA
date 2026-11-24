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

### Circuito real (planta en L, dos salas con nombre)

| Parte | Estado | Notas |
|---|---|---|
| `museo.json` | 🟡 aproximado | Del dibujo de Adrián, corregido con IR. Zona de Da Vinci **sin confirmar**. Leer `estado_del_plano` y `puntos_medidos` dentro del fichero |
| Coordenadas de la sala de los dinosaurios | ✅ (108, −140) cm | Medida con la ruta guiada; sin centrar |
| Coordenadas de la sala de Da Vinci | ❌ dudosa (303, −40) | La odometría dice dentro, pero el robot quedó **fuera** de la sala. Falta saber por dónde se entra |
| P12 ruta guiada (`laboratorio/p12_ruta_guiada.py`): girar 90° y recto hasta pared | ✅ dinosaurios · 🟡 Da Vinci | Incluye «cuadrarse con la pared», que funciona en el robot |
| P11 mapa con los IR por rebotes | 🟡 | Funciona pero va en zigzag; Adrián prefiere la ruta guiada |
| P10 ruta por coordenadas fijas | ❌ | Necesita un plano exacto; sustituida por P12 |
| Vista en directo del mapa (`laboratorio/en_directo.py`) | ✅ | Ventana y web en `http://<ip del portátil>:8001` |

## Origen y ejes del plano

Origen (0, 0): el robot recién salido de la base, mirando hacia la sala (eje x). El eje y positivo va hacia la pared de
arriba del dibujo de Adrián. Medidas en cm; las baldosas del suelo miden 60 cm. `python -m laboratorio.plano_circuito`
dibuja el plano.

## Pendiente (en este orden)

1. Saber por dónde se entra a la sala de Da Vinci; corregir esa zona de `museo.json` y el tramo `davinci` de P12.
2. Centrar las salas: ir a la pared de cada lado y quedarse en el medio (papeles «SALA DINOS» y «SALA DA VINCI» del
   suelo como referencia).
3. Pasar por detrás del cubo de agua como por un pasillo y entrar en las salas sin bloquearse.
4. Separarse unos 15 cm de la pared después de cuadrarse, para no rozar al avanzar paralelo a ella.
5. Repetir con el portátil encima (márgenes grandes), poner las marcas ArUco y hacer la misión completa.
6. Informe final: entrega el 08/12/2026 a las 14:00.

## Cómo se trabaja en el laboratorio

Uno coloca el robot y dice «ya»; la IA lanza la prueba (`python -m laboratorio.pNN_...`), lee la consola y mira las
imágenes de `datos/recorridos/`. Las pruebas con robot se desconectan solas al acabar. La batería del portátil dura
poco: enchufado siempre que el robot no lo lleve encima. Cada resultado se apunta en `laboratorio/resultados.md`.
