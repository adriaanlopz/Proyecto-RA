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
- Antes de subir: `python -m unittest discover -s tests -t .` tiene que dar OK (ahora 61 pruebas).

## Puesta en marcha (Windows)

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m unittest discover -s tests -t .
.venv\Scripts\python main.py --simulado --visor
```

Con el robot: Bluetooth del portátil encendido, robot encendido y ninguna app de iRobot conectada a él (solo admite una
conexión). Si da «Unreachable», **reiniciar el robot** (botón central 10 s y volver a ponerlo en la base). El
portátil, cerca del centro del circuito: lejos se corta el Bluetooth. Si la carpeta del proyecto tiene tildes o «º»,
lanzar las pruebas P11 y P12 con `--sin-ventana` (OpenCV no abre imágenes en esas rutas).

## Estado por partes (24/11/2026, tarde)

Última sesión: `laboratorio/resultados.md`, «Sesión 5». Resumen rápido: el robot (sin el portátil encima) hace el
recorrido completo base → dinosaurios → inicio → Da Vinci → base **sin choques** con `--tramo completo`; lo que falla
es acoplarse al final (arreglo subido sin probar) y que en el pasillo de entrada a Da Vinci va demasiado pegado a la
pared exterior de cartón.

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
| Rodear obstáculos (`robot/piloto.py`) | 🟡 | 24/11: ya no se queda girando con paredes cerca (gira en el sitio sin repulsión; solo cuenta como obstáculo lo que está en su pasillo). Salir de Da Vinci ✅ en el robot. Pasillos de 44-50 cm: aún falla en el simulador. Con el portátil encima **sin volver a probar** |
| Acoplarse al volver de una ruta larga | 🟡 | Desde 1,2-2 m y de frente ✅. Llegando cerca (40-60 cm) y de lado ❌. Arreglo en P12 (punto de espera a 1,5 m y reintentos) **sin probar** |
| Modo sin portátil (`laboratorio/comun.modo_sin_portatil`) | ✅ | Robot solo: 15 cm/s, frenada casi inmediata, parada a 15 cm |

### Circuito real (planta en L, dos salas con nombre)

| Parte | Estado | Notas |
|---|---|---|
| `museo.json` | 🟡 aproximado | Corregido el 24/11: cubo de agua en (95, 50), pared del fondo en x = 385, fondo de dinosaurios en y = −175. La pared de arriba es la del aula (madera) y está más lejos que y = 102. Leer `estado_del_plano` y `puntos_medidos` |
| Coordenadas de la sala de los dinosaurios | ✅ (110, −144) cm | Medida varias veces con la ruta guiada; sin centrar |
| Coordenadas de la sala de Da Vinci | ✅ (350, −30 a 10) cm | Se entra **por arriba de la caja de la punta de NIRYO**: recto hasta NIRYO, retrocede 40, sube, derecha hasta la pared del fondo y baja. Sin centrar |
| P12 ruta guiada (`laboratorio/p12_ruta_guiada.py`): girar 90° y recto hasta pared | ✅ dinosaurios · ✅ Da Vinci · 🟡 vuelta y acople | `--tramo completo`: todo y vuelta a la base. Arrancar **acoplado** y con `--sin-ventana`. Toca a propósito la pared del aula (único toque intencionado). En el pasillo de Da Vinci va demasiado pegado a la pared exterior |
| P11 mapa con los IR por rebotes | 🟡 | Funciona pero va en zigzag y no entra en las salas; mejor la ruta guiada |
| P10 ruta por coordenadas fijas | ❌ | Necesita un plano exacto; sustituida por P12 |
| Vista en directo del mapa (`laboratorio/en_directo.py`) | ✅ | Ventana y web en `http://<ip del portátil>:8001` |

## Cómo retomarlo (desde el 24/11)

1. `git pull` y `.venv\Scripts\python -m unittest discover -s tests -t .` (61 pruebas OK).
2. Robot sin el portátil encima, **acoplado en la base** (luz de carga encendida). Si no empieza acoplado, el (0, 0) y
   el rumbo salen mal y todo el plano queda girado.
3. Recorrido completo: `.venv\Scripts\python -m laboratorio.p12_ruta_guiada --tramo completo --sin-ventana` y abrir
   `http://localhost:8001` (o `http://<ip del portátil>:8001` desde el móvil) para verlo en directo.
4. Qué tiene que pasar: dinosaurios (≈ 110, −140) → vuelta al inicio → recto hasta NIRYO → sube → **toca a propósito
   la pared del aula** (único toque intencionado) y se separa 10 cm → derecha hasta la pared del fondo → baja a Da
   Vinci (≈ 350, −30 a 10) → vuelve por arriba → baja por debajo del cubo → punto de espera a 1,5 m → se acopla.
5. Cualquier otro toque es un choque: levantar el robot (se para solo) y apuntarlo en `laboratorio/resultados.md`.
6. Siguiente tarea: el punto 1 de «Pendiente» (pasillo de entrada a Da Vinci). Los cambios de la ruta están en las
   listas `DA_VINCI` y `VUELTA_BASE` de `laboratorio/p12_ruta_guiada.py`; el detalle de cada intento, en
   `laboratorio/resultados.md` («Sesión 5»).

## Errores conocidos (24/11)

| Error | Dónde | Estado / qué hacer |
|---|---|---|
| En el pasillo de entrada a Da Vinci va demasiado pegado a la pared exterior de cartón | P12, `acercarse(8)` antes de bajar | ❌ Abierto, **prioridad 1**. Centrarlo midiendo los dos lados con los IR |
| No se acopla si llega a la base cerca (40-60 cm) y de lado; la orden del robot retrocede y se rinde | Final de la vuelta | 🟡 Arreglo subido sin probar: punto de espera a 1,5 m y 3 reintentos alejándose 30 cm |
| La odometría acumula 20-50 cm y varios grados en el recorrido completo | Todo el recorrido | 🟡 Se compensa cuadrándose con las paredes y con márgenes; no hay corrección absoluta hasta poner las marcas ArUco |
| Los IR casi no ven el cubo de agua (plástico azul brillante) ni miden bien la pared del aula (madera brillante) | Cubo (95, 50) y pared de arriba | 🟡 El cubo está en `museo.json` y la ruta lo evita; en la pared del aula se toca a propósito y se retrocede |
| El piloto falla en pasillos de 44-50 cm (a veces «bloqueado» o roce suave) | `robot/piloto.py`, solo visto en el simulador | 🟡 Abierto |
| P11 no entra en las salas: rebota en el centro de la sala principal | `laboratorio/p11_mapa_ir.py` | 🟡 Usar P12 para mapear |
| P11 y P12 se cortan con un error de `imshow` | Carpetas con tildes o «º» | ✅ Lanzar con `--sin-ventana` |
| Si P12 no empieza acoplado, todo el plano queda girado y va a la sala equivocada | Arranque de P12 | ✅ Empezar siempre acoplado |
| Al cerrar el programa con el robot en marcha puede seguir moviéndose unos segundos | Cualquier prueba | ✅ Levantar el robot para pararlo (se para solo) |
| La pared de arriba está más lejos que en el plano (tocada en y ≈ 99-115 frente a 102) | `museo.json` | 🟡 Sin corregir en el plano: medirla con cinta |

## Origen y ejes del plano

Origen (0, 0): el robot recién salido de la base, mirando hacia la sala (eje x). El eje y positivo va hacia la pared de
arriba del dibujo de Adrián. Medidas en cm; las baldosas del suelo miden 60 cm. `python -m laboratorio.plano_circuito`
dibuja el plano.

## Pendiente (en este orden)

1. **Pasillo de entrada a Da Vinci: va demasiado pegado a la pared exterior de cartón** (la del fondo, por
   `acercarse(8)`). Centrarlo midiendo los dos lados con los IR al bajar, o dejar más distancia comprobando que no
   roza lo que hay a la derecha.
2. Probar con el robot el acoplamiento nuevo de `--tramo completo` (punto de espera a 1,5 m y reintentos).
3. Centrar las salas: ir a la pared de cada lado y quedarse en el medio (papeles «SALA DINOS» y «SALA DA VINCI» del
   suelo como referencia).
4. Pasillos estrechos (44-50 cm) en el piloto.
5. Repetir con el portátil encima (márgenes grandes), poner las marcas ArUco y hacer la misión completa.
6. Informe final: entrega el 08/12/2026 a las 14:00.

Resuelto el 24/11: por dónde se entra a Da Vinci, pasar por el cubo de agua sin chocar (la vuelta va por debajo) y
separarse de la pared después de cuadrarse (en la pared del aula, tocándola y retrocediendo).

## Cómo se trabaja en el laboratorio

Uno coloca el robot y dice «ya»; la IA lanza la prueba (`python -m laboratorio.pNN_...`), lee la consola y mira las
imágenes de `datos/recorridos/`. Las pruebas con robot se desconectan solas al acabar. La batería del portátil dura
poco: enchufado siempre que el robot no lo lleve encima. Cada resultado se apunta en `laboratorio/resultados.md`.
