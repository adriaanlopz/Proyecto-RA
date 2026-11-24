# Pruebas en el laboratorio

Qué hay que probar con el robot, en qué orden y qué apuntar. Cada prueba tiene su programa en esta carpeta y se
ejecuta **desde la carpeta raíz del repositorio**:

```bash
python -m laboratorio.p01_conexion
```

El orden importa: cada prueba da un dato que necesita la siguiente. Los resultados van a la hoja del final, que
después sirve para el apartado de resultados del informe.

## Antes de ir (en casa)

| Tarea | Cómo |
|---|---|
| Instalar las librerías | `pip install -r requirements.txt` (incluye YOLO; la primera vez descarga un modelo de unos 6 MB) |
| Imprimir las marcas | `vision/imprimir/marcas_aruco_A4.pdf` en papel mate, a tamaño real (15 cm). La **marca 0** va detrás de la base |
| Imprimir el tablero de calibración | `vision/imprimir/tablero_calibracion_A4.pdf`, pegado a un cartón plano |
| Elegir las «obras» | Objetos apoyados en el suelo, de 10 a 60 cm de ancho y de un **color que no se parezca al del suelo**. No hace falta que tengan nombre: el robot vigila lo que sobresale del suelo. Más una mochila para la prueba del objeto nuevo |
| Crear el bot de Telegram | Con @BotFather. Copiar `.env.example` a `.env`, poner el token y ejecutar la P08 para sacar el chat_id |
| Llevar | Cinta métrica, cinta adhesiva, bridas, antideslizante para el portátil y cargador del portátil |

## Sesión 1 · Robot y montaje (unos 45 min)

| Prueba | Qué hacer | Está bien si | Si falla |
|---|---|---|---|
| **P01 conexión** | `python -m laboratorio.p01_conexion` | Muestra la batería, cambia de luces, suena y lee los IR | Comprobar el nombre del robot en `config.py` (`NOMBRE_ROBOT`) |
| **Montaje** | Portátil centrado, con antideslizante y bridas por los agujeros de la tapa. Tapa abierta y fija | No se mueve al empujar el robot con la mano | Más bridas o una cuña en la bisagra |
| **P02 IR** | Caja delante a 10, 20 y 30 cm del sensor central | El IR central marca la distancia con un error de menos de 3 cm | La calibración de la Lab 02 no vale con el portátil: recalibrar |
| **P03 odometría** | Marcar con cinta la posición y la dirección iniciales. Mide el avance real | Error de menos de 3 cm en 1 m y de menos de 5° en una vuelta | Bajar las aceleraciones: es el portátil, que patina |
| **P07 base** | Con el robot acoplado: `python -m laboratorio.p07_acoplar` | Se acopla 3 de 3 veces con el portátil encima | Plan B: que se pare delante de la base, frente a la marca 0 |

## Sesión 2 · Cámara (unos 45 min)

| Prueba | Qué hacer | Está bien si | Si falla |
|---|---|---|---|
| **Altura de la cámara** | Medir del suelo al centro de la webcam con el portátil montado | | Poner el valor en `config.py` (`CAMARA_ALTURA_CM`) |
| **Calibración** | `python vision/calibrar_camara.py 0`. Al menos 10 fotos del tablero en posiciones distintas y C para calcular | Error de reproyección menor de 1 px | Fotos más nítidas, con buena luz y el tablero en todas las zonas de la imagen |
| **P04 marcas** | `python -m laboratorio.p04_camara`. Marca a 50, 100, 200 y 300 cm medidos con cinta | Error de menos del 3 %; anotar la distancia máxima a la que la sigue viendo | Si se pierde antes de 3 m, bajar `ALCANCE_MARCAS_CM` y acercar las marcas |
| **P04 objetos** | Portátil montado en el robot: `python -m laboratorio.p04_camara --altura <la medida>`. Al arrancar, suelo libre delante. Cada obra a 100, 150 y 200 cm | Sale recuadrada como «objeto»; la distancia falla menos de 20 cm y el ancho menos de 5 cm | Pulsar M para ver el suelo detectado (verde): si la obra se pinta de verde, se parece al suelo y hay que cambiarla. Si siempre mide de más o de menos, ajustar `CAMARA_INCLINACION_GRADOS` |
| **P04 mini ronda** | Con las obras colocadas, pulsar R. Después poner la mochila, quitar una obra y cruzar por delante | Avisa de NUEVO, FALTA y PERSECUCIÓN, cada uno con su foto en `datos/capturas` | Si avisa de cosas que no están, pulsar F para que aprenda otra vez el suelo, con buena luz |
| **P05 relocalización** | Robot quieto delante de una marca de posición conocida. Medir con cinta dónde están la marca y el robot | La pose calculada falla menos de 5 cm y 3° | Repetir la calibración de la cámara |

Ejemplo de la P05: `python -m laboratorio.p05_relocalizacion --marca 1 --x 120 --y 200 --theta -90`. Las
coordenadas van en cm desde la base, y `--theta` es la dirección hacia la que mira la marca en el plano: 0 si mira hacia +x, 90 hacia +y, 180 hacia -x y -90 hacia -y.

## Sesión 3 · Navegación, avisos y persecución (unos 45 min)

| Prueba | Qué hacer | Está bien si | Si falla |
|---|---|---|---|
| **P06 piloto libre** | `python -m laboratorio.p06_piloto` sin nada delante | Llega a 150 cm (menos de 8 cm de error) y vuelve | Revisar la P03 |
| **P06 con obstáculo** | Una caja a mitad de camino | La rodea o se para y dice «bloqueado», sin chocar | Subir `D_PARADA_CM` o `GANANCIA_REPULSION` |
| **P08 Telegram** | `python -m laboratorio.p08_telegram` y pulsar un botón en el móvil | Llega el aviso con el plano y se lee la respuesta | Revisar el token y el chat_id del `.env`, y que el portátil tenga Internet |
| **P09 persecución** | Un compañero cruza despacio a unos 2 m | Confirma, le sigue a 1 m, nunca a menos de 70 cm, avisa y para a los 30 s | Si no le detecta, más luz o cruzar más cerca; si se acerca demasiado, subir `DISTANCIA_MINIMA_CM` |

## Sesión 4 · Misión completa en un museo pequeño

Montaje mínimo: una sala con 3 o 4 marcas en las paredes y la marca 0 detrás de la base. Cada marca tiene que
verse desde otra a menos de 3 m. Dos o tres «obras» en el suelo, lejos de los caminos entre marcas, a 50 cm o más de las paredes (lo que está pegado a una pared se toma por su base y no se vigila) y de un color distinto al del suelo (el cartón marrón claro no se ve en un suelo de madera). Al arrancar, 1 m de suelo libre delante del robot. Las salas y
las paredes, medidas en cm desde la base, se escriben en `museo.json`.

| Paso | Comando | Está bien si |
|---|---|---|
| **Mapeo** | `python main.py --visor --rondas 0` | Crea un nodo por marca y guarda las obras. Medir con cinta dónde está cada marca y compararlo con el visor: menos de 15 cm de error |
| **Ronda sin cambios** | `python main.py --solo-rondas` | No avisa de nada: cero falsas alarmas |
| **Ronda con cambios** | Poner la mochila, quitar una obra y repetir | Avisa de las dos con foto y ubicación por Telegram. La mochila, a menos de 30 cm de su sitio real |
| **Aprender** | Pulsar «Es normal» en la mochila y hacer otra ronda | Ya no avisa de la mochila |
| **Intruso** | Durante una ronda, alguien cruza la sala | Interrumpe la ronda, le sigue, avisa y después sigue la ronda |
| **Vuelta a la base** | Al final de cualquier ronda | Se acopla |

El visor 3D se abre en `http://localhost:8000`, o en `http://<ip del portátil>:8000` desde otro dispositivo de la misma red.

## Herramientas para el circuito real (24/11/2026)

Con el robot solo (el portátil en la mesa, por Bluetooth). Estado detallado en `CLAUDE.md` y `resultados.md`.

| Herramienta | Comando | Estado |
|---|---|---|
| Plano del circuito | `python -m laboratorio.plano_circuito` | ✅ Dibuja `museo.json` sobre la cuadrícula de baldosas |
| **P12 ruta guiada** | `python -m laboratorio.p12_ruta_guiada --sin-ventana [--tramo completo/todo/dinosaurios/davinci/davinci-aqui]` | ✅ dinosaurios · ✅ Da Vinci · 🟡 vuelta a la base y acople (`completo`). Empezar acoplado. Girar 90° y recto hasta pared, cuadrándose con cada pared |
| P11 mapa con los IR | `python -m laboratorio.p11_mapa_ir --sin-ventana` | 🟡 Rebota y marca paredes; va en zigzag y no entra en las salas |
| P10 ruta por coordenadas | `python -m laboratorio.p10_recorrido --sin-portatil` | ❌ Necesita un plano exacto |
| Vista en directo | La abren solas P11 y P12 | ✅ Ventana y `http://<ip del portátil>:8001` para el equipo |

## Hoja de resultados

Copiar esta tabla en un documento compartido y rellenarla en cada sesión: es la base del apartado de resultados del informe.

| Prueba | Medida | Objetivo | Resultado | Fecha |
|---|---|---|---|---|
| P02 IR | Error del sensor central a 10 / 20 / 30 cm | < 3 cm | | |
| P03 odometría | Error en 1 m · en una vuelta | < 3 cm · < 5° | | |
| P07 base | Acoplamientos con el portátil encima | 3 de 3 | | |
| P04 marcas | Error a 100 / 200 cm · alcance máximo | < 3 % · ≥ 3 m | | |
| P04 objetos | Error de distancia y de ancho de cada obra a 150 cm | < 20 cm · < 5 cm | | |
| P04 mini ronda | Nuevos, faltas e intrusos detectados · falsas alarmas | Todos · 0 | | |
| P05 relocalización | Error de posición · de rumbo | < 5 cm · < 3° | | |
| P06 piloto | Error de llegada · con obstáculo | < 8 cm · sin choque | | |
| P08 Telegram | Tiempo hasta que llega el aviso | < 10 s | | |
| P09 persecución | Distancia mínima al intruso · tiempo siguiéndolo | ≥ 70 cm · hasta 30 s | | |
| Misión | Error medio del mapa · falsas alarmas · error de la mochila | < 15 cm · 0 · < 30 cm | | |
